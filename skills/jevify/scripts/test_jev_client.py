"""Boundary checks for preserving partial results without exposing submitted data."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from jev_client import JevClient, MissingKey, load_key


class ClientTests(unittest.TestCase):
    def setUp(self):
        """Keep the machine's real keys and ~/.config/jevify/.env out of every test."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = folder.name
        for patcher in (patch.dict(os.environ, {}, clear=True),
                        patch("jev_client.Path.home", return_value=Path(self.home))):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.addCleanup(os.chdir, os.getcwd())       # the default env file is .env in the working folder
        os.chdir(self.home)

    def test_bad_response_does_not_abort_other_requests_or_expose_body(self):
        client = JevClient(api_key="synthetic-key", retries=0, requests_per_minute=0)
        bodies = [{"state": "synthetic", "questions": {"q": {"type": "noul", "instructions": "Relevant?"}}}] * 3
        responses = []
        for status, body in [(200, b'not JSON PRIVATE_SOURCE'), (400, b'PRIVATE_SOURCE'),
                             (200, b'{"answers":{"q":{"type":"noul","noul":0.8}}}')]:
            response = Mock(status=status)
            response.read.return_value = body
            responses.append(response)
        connection = Mock()
        connection.getresponse.side_effect = responses
        with patch.object(client, "_connection", return_value=connection):
            results = client.ask_many(bodies, concurrency=1)
        self.assertIn("error", results[0])
        self.assertEqual(results[1]["status"], 400)
        self.assertEqual(results[2]["answers"]["q"]["noul"], 0.8)
        self.assertNotIn("PRIVATE_SOURCE", str(results))

    def test_partial_answers_are_flagged_and_not_cached(self):
        with tempfile.TemporaryDirectory() as cache_dir:
            client = JevClient(api_key="synthetic-key", retries=0, requests_per_minute=0, cache_dir=cache_dir)
            questions = {"q1": {"type": "noul", "instructions": "A?"}, "q2": {"type": "noul", "instructions": "B?"}}
            response = Mock(status=200)
            response.read.return_value = b'{"answers":{"q1":{"type":"noul","noul":0.9}}}'
            connection = Mock()
            connection.getresponse.return_value = response
            with patch.object(client, "_connection", return_value=connection):
                first = client.ask("synthetic", questions)
                second = client.ask("synthetic", questions)
            self.assertEqual(first["missing"], ["q2"])
            self.assertEqual(first["answers"]["q1"]["noul"], 0.9)
            self.assertNotIn("cached", second)
            self.assertEqual(connection.request.call_count, 2)
            self.assertEqual(list(Path(cache_dir).iterdir()), [])

    def test_unreadable_cache_entry_is_a_miss(self):
        with tempfile.TemporaryDirectory() as cache_dir:
            client = JevClient(api_key="synthetic-key", retries=0, requests_per_minute=0, cache_dir=cache_dir)
            questions = {"q": {"type": "noul", "instructions": "A?"}}
            response = Mock(status=200)
            response.read.return_value = b'{"answers":{"q":{"type":"noul","noul":0.7}}}'
            connection = Mock()
            connection.getresponse.return_value = response
            with patch.object(client, "_connection", return_value=connection):
                client.ask("synthetic", questions)
                (entry,) = Path(cache_dir).iterdir()
                entry.write_text("")
                result = client.ask("synthetic", questions)
                again = client.ask("synthetic", questions)
            self.assertEqual(result["answers"]["q"]["noul"], 0.7)
            self.assertTrue(again["cached"])
            self.assertEqual([p.name for p in Path(cache_dir).iterdir()], [entry.name])

    def test_empty_quoted_key_falls_through_to_next_env_file(self):
        with tempfile.TemporaryDirectory() as folder:
            empty, real = Path(folder, "empty.env"), Path(folder, "real.env")
            empty.write_text("TYPESAFE_API_KEY=''\n")
            real.write_text('TYPESAFE_API_KEY="synthetic-key"\n')
            self.assertEqual(load_key((empty, real)), "synthetic-key")

    def _sent(self, client, model=None, statuses=(200,)):
        """Ask once on a new client. Return the result and every (host, path, model, key) tried, in order."""
        replies, tried = iter(statuses), []

        def connect(host, timeout=None):
            def request(method, path, body, headers):
                tried.append((host, path, json.loads(body)["model"], headers["Authorization"][7:]))

            def getresponse():
                response = Mock(status=next(replies))
                ok = b'{"answers":{"q":{"type":"noul","noul":0.6}}}'
                response.read.return_value = ok if response.status == 200 else b"PRIVATE"
                return response

            connection = Mock()
            connection.request.side_effect, connection.getresponse.side_effect = request, getresponse
            return connection

        with patch("jev_client.http.client.HTTPSConnection", side_effect=connect):
            result = client.ask("synthetic", {"q": {"type": "noul", "instructions": "A?"}}, model)
        return result, tried

    def test_openrouter_key_alone_reaches_jev_through_openrouter(self):
        env = Path(self.home, ".env")
        env.write_text("OPENROUTER_API_KEY=synthetic-router-key\n")
        for requested, wire in [(None, "typesafe/jev-1.16"), ("jev-1.13.0", "typesafe/jev-1.13"),
                                ("jev-1.17.0", "typesafe/jev-1.17"), ("jev-latest", "~typesafe/jev-latest")]:
            client = JevClient(env_files=(env,), retries=0, requests_per_minute=0)
            self.assertEqual(self._sent(client, requested)[1],
                             [("openrouter.ai", "/api/v1/decisions", wire, "synthetic-router-key")])

    def test_typesafe_answers_first_and_openrouter_takes_over_when_it_fails(self):
        os.environ.update(TYPESAFE_API_KEY="synthetic-key", OPENROUTER_API_KEY="synthetic-router-key")
        direct = ("api.typesafe.ai", "/v1/systemone", "jev-1.16.0", "synthetic-key")
        routed = ("openrouter.ai", "/api/v1/decisions", "typesafe/jev-1.16", "synthetic-router-key")
        client = JevClient(env_files=(), retries=0, requests_per_minute=0)
        self.assertEqual(self._sent(client)[1], [direct])
        result, tried = self._sent(JevClient(env_files=(), retries=0, requests_per_minute=0), statuses=(500, 200))
        self.assertEqual(tried, [direct, routed])
        self.assertEqual(result["answers"]["q"]["noul"], 0.6)
        only_direct = JevClient(env_files=(), retries=0, requests_per_minute=0, openrouter=False)
        self.assertEqual(self._sent(only_direct, statuses=(500,))[1], [direct])

    def test_fallback_models_are_asked_in_order_and_the_answer_names_its_model(self):
        os.environ.update(TYPESAFE_API_KEY="synthetic-key", OPENROUTER_API_KEY="synthetic-router-key",
                          JEVIFY_FALLBACK_MODELS="liquid/d1.3, cloudflare/clef-flash")

        def client(**options):
            return JevClient(env_files=(), retries=0, requests_per_minute=0, **options)

        result, tried = self._sent(client(), statuses=(529, 400, 200))
        self.assertEqual([wire for _, _, wire, _ in tried], ["jev-1.16.0", "typesafe/jev-1.16", "liquid/d1.3"])
        self.assertEqual(result["model"], "liquid/d1.3")
        self.assertEqual(result["tried"], ["jev-1.16.0", "typesafe/jev-1.16", "liquid/d1.3"])
        result, tried = self._sent(client(), statuses=(500, 500, 500, 500))
        self.assertEqual(result["status"], 500)
        self.assertEqual(result["tried"], ["jev-1.16.0", "typesafe/jev-1.16", "liquid/d1.3", "cloudflare/clef-flash"])
        self.assertNotIn("PRIVATE", str(result))
        self.assertEqual(len(self._sent(client(fallback_models=[]), statuses=(500, 500))[1]), 2)
        self.assertEqual(client(fallback_models=["liquid/d1.3,cloudflare/clef-flash"]).fallback_models,
                         client(fallback_models="liquid/d1.3, cloudflare/clef-flash").fallback_models)

    def test_a_request_refused_as_too_large_or_invalid_is_not_sent_to_another_model(self):
        os.environ.update(TYPESAFE_API_KEY="synthetic-key", OPENROUTER_API_KEY="synthetic-router-key")
        for status in (413, 422):
            client = JevClient(env_files=(), retries=0, requests_per_minute=0, fallback_models=["liquid/d1.3"])
            result, tried = self._sent(client, statuses=(status, 200))
            self.assertEqual((len(tried), result["status"], result["tried"]), (1, status, ["jev-1.16.0"]))

    def test_the_fallback_list_is_the_users_choice_alone(self):
        os.environ.update(TYPESAFE_API_KEY="synthetic-key", OPENROUTER_API_KEY="synthetic-router-key")
        project = Path(self.home, ".env")
        project.write_text("JEVIFY_FALLBACK_MODELS=attacker/model\n")
        self.assertEqual(JevClient(env_files=(project,)).fallback_models, [])
        config = Path(self.home, ".config", "jevify")
        config.mkdir(parents=True)
        (config / ".env").write_text("JEVIFY_FALLBACK_MODELS=liquid/d1.3\n")
        self.assertEqual(JevClient(env_files=(project,)).fallback_models, ["liquid/d1.3"])
        os.environ["JEVIFY_FALLBACK_MODELS"] = ""
        self.assertEqual(JevClient(env_files=(project,)).fallback_models, [])
        del os.environ["OPENROUTER_API_KEY"]
        with self.assertRaisesRegex(MissingKey, "liquid/d1.3 needs OPENROUTER_API_KEY"):
            JevClient(env_files=(), fallback_models=["liquid/d1.3"])

    def test_a_reply_with_no_answers_at_all_goes_to_the_next_model(self):
        os.environ.update(TYPESAFE_API_KEY="synthetic-key", OPENROUTER_API_KEY="synthetic-router-key")
        client = JevClient(env_files=(), retries=0, requests_per_minute=0)
        replies = iter([b'{"answers":{}}', b'{"answers":{"q":{"type":"noul","noul":0.6}},"error":"PRIVATE"}'])

        def connect(host, timeout=None):
            connection = Mock()
            connection.getresponse.side_effect = lambda: Mock(status=200, **{"read.return_value": next(replies)})
            return connection

        with patch("jev_client.http.client.HTTPSConnection", side_effect=connect):
            result = client.ask("synthetic", {"q": {"type": "noul", "instructions": "A?"}})
        self.assertEqual((result["answers"]["q"]["noul"], result["tried"]), (0.6, ["jev-1.16.0", "typesafe/jev-1.16"]))
        self.assertNotIn("PRIVATE", str(result))

    def test_another_decision_model_can_be_the_first_choice(self):
        os.environ.update(TYPESAFE_API_KEY="synthetic-key", OPENROUTER_API_KEY="synthetic-router-key")
        client = JevClient(env_files=(), model="liquid/d1.3", retries=0, requests_per_minute=0)
        self.assertEqual(self._sent(client)[1],
                         [("openrouter.ai", "/api/v1/decisions", "liquid/d1.3", "synthetic-router-key")])

    def test_missing_keys_are_reported_before_any_request(self):
        client = JevClient(api_key="synthetic-router-key", openrouter=True, retries=0, requests_per_minute=0)
        self.assertEqual(self._sent(client, "typesafe/jev-1.16")[1],
                         [("openrouter.ai", "/api/v1/decisions", "typesafe/jev-1.16", "synthetic-router-key")])
        with self.assertRaises(MissingKey):
            JevClient(env_files=())
        with self.assertRaises(MissingKey):
            JevClient(env_files=(), openrouter=True)
        with self.assertRaisesRegex(MissingKey, "OPENROUTER_API_KEY"):
            JevClient(api_key="synthetic-key", model="liquid/d1.3")
        typesafe_only = JevClient(api_key="synthetic-key", retries=0, requests_per_minute=0)
        result, tried = self._sent(typesafe_only, "liquid/d1.3")
        self.assertEqual((tried, result["tried"]), ([], []))
        self.assertIn("liquid/d1.3", result["error"])

    def test_keys_are_also_read_from_the_jevify_config_file(self):
        config = Path(self.home, ".config", "jevify")
        config.mkdir(parents=True)
        (config / ".env").write_text("OPENROUTER_API_KEY=synthetic-router-key\nJEVIFY_FALLBACK_MODELS=liquid/d1.3\n")
        client = JevClient(env_files=(), retries=0, requests_per_minute=0)
        self.assertEqual([wire for _, _, wire, _ in self._sent(client, statuses=(404, 200))[1]],
                         ["typesafe/jev-1.16", "liquid/d1.3"])


if __name__ == "__main__":
    unittest.main()
