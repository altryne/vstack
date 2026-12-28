"""Small, fast System One client for Jev and other decision models. Standard library only; copy or import it.

    from jev_client import JevClient
    client = JevClient()                                  # reads TYPESAFE_API_KEY and OPENROUTER_API_KEY
    answers = client.ask(state, questions)["answers"]     # one request
    results = client.ask_many(bodies, concurrency=16)     # many requests at once, results in input order
    client = JevClient(cache_dir=".jev-cache")            # a rerun reuses each complete answer
    client = JevClient(fallback_models=["liquid/d1.3"])   # asked when Jev does not answer; needs an OpenRouter key

Each response names the `model` that answered. Probabilities from two models are not on one scale.

Speed comes from three things, in this order:
1. Pack independent questions into one request. They run in parallel server-side and state is billed once.
2. Send the requests you still have concurrently (`ask_many`), over reused connections.
3. Stay under the account rate limits so nothing is spent on 429 backoff (`requests_per_minute`).

A failed request comes back as {"error": ...}. A failure is "not judged", never a negative answer.
Check https://docs.typesafe.ai/models for current limits and price before relying on the defaults.
"""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import random
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Iterable, NamedTuple

HOST = "api.typesafe.ai"
PATH = "/v1/systemone"
DEFAULT_MODEL = "jev-1.16.0"
KEY_ENV = "TYPESAFE_API_KEY"
KEY_URL = "https://console.typesafe.ai/settings/keys"
OPENROUTER_HOST = "openrouter.ai"
OPENROUTER_PATH = "/api/v1/decisions"
OPENROUTER_KEY_ENV = "OPENROUTER_API_KEY"
FALLBACK_ENV = "JEVIFY_FALLBACK_MODELS"
RETRY_STATUSES = {429, 529}
OWN_FAULT_STATUSES = {413, 422}  # the request is too large or invalid, so no other model is asked


KEY_HELP = (f"{KEY_ENV} is not set. Create a key at {KEY_URL}, then `export {KEY_ENV}=...` "
            f"or add `{KEY_ENV}=...` to a git-ignored .env file. {OPENROUTER_KEY_ENV} also works.")


class MissingKey(RuntimeError):
    pass


class Route(NamedTuple):
    """One place a request can be sent. `model` is the id that host expects."""
    host: str
    path: str
    key: str
    model: str


def openrouter_model(model: str) -> str:
    """OpenRouter's slug for a model. It rejects TypeSafe's bare ids such as `jev-1.16.0` with HTTP 400."""
    if "/" in model:
        return model
    if model == "jev-latest":
        return "~typesafe/jev-latest"
    version = re.fullmatch(r"jev-(\d+\.\d+)\.\d+", model)
    return f"typesafe/jev-{version[1]}" if version else model


def same_model(name: str) -> str:
    """One name for a model whichever host answered: OpenRouter reports `typesafe/jev-1.16-20261216`
    where TypeSafe reports `jev-1.16.0`."""
    return re.sub(r"-\d{8}$", "", openrouter_model(name))


def find_key(name: str, env_files: Iterable[str | Path] = (".env",)) -> str | None:
    """Return the named setting from the environment, else from a NAME=value line in the given env files,
    else from ~/.config/jevify/.env."""
    key = os.environ.get(name, "").strip()
    if key:
        return key
    env_files = (*env_files, Path.home() / ".config" / "jevify" / ".env")
    for env_file in env_files:
        path = Path(env_file)
        if not path.is_file():
            continue
        for line in path.read_text().splitlines():
            found, _, value = line.strip().removeprefix("export ").partition("=")
            value = value.strip().strip("\"'")
            if found.strip() == name and value:
                return value
    return None


def load_key(env_files: Iterable[str | Path] = (".env",)) -> str:
    """Return TYPESAFE_API_KEY from wherever `find_key` looks. The value is never printed or logged."""
    key = find_key(KEY_ENV, env_files)
    if key:
        return key
    raise MissingKey(KEY_HELP)


class JevClient:
    def __init__(self, api_key: str | None = None, model: str = DEFAULT_MODEL, timeout: float = 30.0,
                 retries: int = 3, requests_per_minute: int = 1200, env_files: Iterable[str | Path] = (".env",),
                 cache_dir: str | Path | None = None, openrouter: bool | None = None,
                 fallback_models: Iterable[str] | None = None):
        """`model` is asked first, then each of `fallback_models`.

        The default fallback list is JEVIFY_FALLBACK_MODELS, comma-separated, from the environment or
        ~/.config/jevify/.env. A project env file cannot set it, and an empty value in the environment turns
        it off. A TypeSafe id such as `jev-1.16.0` goes to TypeSafe, then to OpenRouter, for each key that is found.
        An OpenRouter slug such as `liquid/d1.3` needs OPENROUTER_API_KEY.
        `api_key` is a TypeSafe key. With `openrouter=True` it is an OpenRouter key and TypeSafe is not called.
        `openrouter=False` keeps every request on TypeSafe.
        """
        self._typesafe_key = None if openrouter else api_key or find_key(KEY_ENV, env_files)
        self._openrouter_key = None if openrouter is False else (
            (api_key if openrouter else None) or find_key(OPENROUTER_KEY_ENV, env_files))
        if fallback_models is None:
            fallback_models = os.environ[FALLBACK_ENV] if FALLBACK_ENV in os.environ else find_key(FALLBACK_ENV, ())
        if isinstance(fallback_models, str):
            fallback_models = [fallback_models]
        self.model, self.timeout, self.retries = model, timeout, retries
        self.fallback_models = [name.strip() for entry in fallback_models or () for name in entry.split(",")
                                if name.strip()]
        for name in (model, *self.fallback_models):  # a model the user named is never dropped without a word
            if not self._routes(name):
                if "/" not in name and openrouter is not True:
                    raise MissingKey(KEY_HELP)
                raise MissingKey(f"{name} needs {OPENROUTER_KEY_ENV}, which is not set or not in use.")
        self._interval = 60.0 / requests_per_minute if requests_per_minute else 0.0
        self._pace_lock, self._next_start = threading.Lock(), 0.0
        self._local = threading.local()
        self.cache_dir = Path(cache_dir) if cache_dir else None
        if self.cache_dir:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _routes(self, model: str) -> list[Route]:
        """Where this client's keys can reach `model`: TypeSafe directly, then OpenRouter."""
        routes = []
        if self._typesafe_key and "/" not in model:
            routes.append(Route(HOST, PATH, self._typesafe_key, model))
        if self._openrouter_key:
            routes.append(Route(OPENROUTER_HOST, OPENROUTER_PATH, self._openrouter_key, openrouter_model(model)))
        return routes

    def _chain(self, model: str) -> list[Route]:
        """Every route to try for a request, in order: the requested model, then the fallback models."""
        return [route for name in dict.fromkeys([model, *self.fallback_models]) for route in self._routes(name)]

    def _pace(self) -> None:
        """Space request starts evenly so a burst does not trip the requests-per-minute limit."""
        if not self._interval:
            return
        with self._pace_lock:
            now = time.monotonic()
            start = max(now, self._next_start)
            self._next_start = start + self._interval
        if start > now:
            time.sleep(start - now)

    def _connection(self, host: str, fresh: bool = False) -> http.client.HTTPSConnection:
        if not hasattr(self._local, "connections"):
            self._local.connections = {}             # one reused connection per host, per worker thread
        if fresh or host not in self._local.connections:
            self._local.connections[host] = http.client.HTTPSConnection(host, timeout=self.timeout)
        return self._local.connections[host]

    def ask(self, state: Any, questions: dict[str, Any], model: str | None = None) -> dict[str, Any]:
        """One request. Returns the response plus `seconds`, or {"error": ..., "status": ...}.

        A route that returns no answers hands the request to the next route, unless it refused the request
        as too large or invalid. `model` says which one answered. `tried` lists every model asked when
        there was more than one, or when none answered.
        """
        model = model or self.model
        if not self._routes(model):
            return {"error": f"No API key found that can reach {model}.", "tried": []}
        result: dict[str, Any] = {}
        tried: list[str] = []
        for route in self._chain(model):
            tried.append(route.model)
            result = self._send(route, state, questions)
            if "answers" in result:
                return {**result, "tried": tried} if len(tried) > 1 else result
            if result.get("status") in OWN_FAULT_STATUSES:
                break
        return {**result, "tried": tried}

    def _send(self, route: Route, state: Any, questions: dict[str, Any]) -> dict[str, Any]:
        payload = json.dumps({"model": route.model, "state": state, "questions": questions}, sort_keys=True)
        cached = self.cache_dir / f"{hashlib.sha256(payload.encode()).hexdigest()}.json" if self.cache_dir else None
        if cached and cached.exists():
            try:
                return {**json.loads(cached.read_text()), "seconds": 0.0, "cached": True}
            except (OSError, json.JSONDecodeError, TypeError):
                pass                             # an unreadable entry is a miss; the request is sent again
        headers = {"Authorization": f"Bearer {route.key}", "Content-Type": "application/json"}
        last_error: dict[str, Any] = {"error": "not attempted"}
        for attempt in range(self.retries + 1):
            self._pace()
            started = time.perf_counter()
            try:
                connection = self._connection(route.host)
                connection.request("POST", route.path, body=payload, headers=headers)
                response = connection.getresponse()
                text = response.read().decode(errors="replace")
            except (OSError, http.client.HTTPException) as error:
                self._connection(route.host, fresh=True)
                last_error = {"error": f"{type(error).__name__}: {error}"}
            else:
                if response.status == 200:
                    try:
                        result = json.loads(text)
                    except json.JSONDecodeError:
                        return {"error": "Malformed JSON response; request was not judged.", "status": 200}
                    if not isinstance(result, dict) or not isinstance(result.get("answers"), dict) \
                            or (questions and not result["answers"]):
                        return {"error": "Missing answers in response; request was not judged.", "status": 200}
                    result.setdefault("model", route.model)
                    result.pop("error", None)        # provider text stays out of results, as with error bodies
                    missing = sorted(set(questions) - set(result["answers"]))
                    if missing:              # keep the answers that came back, but never cache a partial result
                        return {**result, "seconds": time.perf_counter() - started, "missing": missing}
                    if cached:                       # only complete successes are stored, so failures are retried next run
                        partial = cached.with_name(f"{cached.name}.{os.getpid()}.{threading.get_ident()}.tmp")
                        partial.write_text(json.dumps(result))
                        os.replace(partial, cached)  # readers see the whole entry or none
                    return {**result, "seconds": time.perf_counter() - started}
                last_error = {"error": "Provider rejected the request; response body omitted to protect submitted data.",
                              "status": response.status}
                if response.status not in RETRY_STATUSES:
                    return last_error
                retry_after = response.getheader("Retry-After", "")
                if attempt < self.retries and retry_after.replace(".", "", 1).isdigit():
                    time.sleep(min(30.0, float(retry_after)))
                    continue
            if attempt < self.retries:
                time.sleep(min(8.0, 0.25 * 2**attempt) * (0.5 + random.random()))
        return last_error

    def ask_many(self, bodies: list[dict[str, Any]], concurrency: int = 16) -> list[dict[str, Any]]:
        """Send request bodies ({"state", "questions", optional "model"}) concurrently. Results keep input order."""
        def one(body: dict[str, Any]) -> dict[str, Any]:
            return self.ask(body["state"], body["questions"], body.get("model"))
        with ThreadPoolExecutor(max_workers=max(1, min(concurrency, len(bodies) or 1))) as pool:
            return list(pool.map(one, bodies))


def chunk(items: list[Any], size: int) -> list[list[Any]]:
    """Split candidates into request-sized groups."""
    return [items[start:start + size] for start in range(0, len(items), size)]
