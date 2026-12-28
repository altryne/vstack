# Running Jev

Use this reference for execution, credentials, other decision models, batching, and failures. For large-input commands and source retrieval, read [agent-workflows.md](agent-workflows.md). For a specific recurring failure, consult [field-notes.md](field-notes.md); those historical examples are not prerequisites for a scan.

## Choose the runtime

Use the existing TypeSafe tool or the project's matching official SDK when available. The [official Python SDK](https://docs.typesafe.ai/sdk/python) works without npm. The bundled [jev_client.py](../scripts/jev_client.py) additionally avoids third-party Python packages, which suits assistants that can execute Python but cannot install dependencies. Import or copy it for a standalone task; keep product integrations in their existing stack.

The bundled command-line helpers resolve imports relative to themselves. Run them from the task directory and use absolute script paths resolved from the installed skill location. Keep outputs and project credentials with the task. Inspect `--help` for current flags.

## Credentials

The helpers look for `TYPESAFE_API_KEY` and `OPENROUTER_API_KEY` in the environment, then in `.env` or the file given with `--env-file`, then in `~/.config/jevify/.env`. Check for the keys by presence only. Create a TypeSafe key at [the TypeSafe console](https://console.typesafe.ai/settings/keys).

With a TypeSafe key, the bundled client calls `https://api.typesafe.ai/v1/systemone`. With only an OpenRouter key, it reaches Jev at `https://openrouter.ai/api/v1/decisions`, which takes the same request and adds `provider` and `usage.cost` to the response. OpenRouter names the model `typesafe/jev-1.16` and rejects a bare id such as `jev-1.16.0` with HTTP 400. The client translates the id, so `scan.py` and `run_cases.py` work unchanged. With both keys, TypeSafe answers first and OpenRouter takes over a request that TypeSafe fails. Pass `openrouter=True` or `openrouter=False` to `JevClient` to stay on one of them. Report OpenRouter's `usage.cost` as the billed figure for the requests it served.

If neither key is set, tell the user the variable name and console location once. They can export it in the process environment or set it in a git-ignored project env file. Continue local parsing, question design, or dry-run sizing while waiting. Stop credential lookup at the three places above.

Keep credentials out of prompts, logs, code, and run records. Web applications keep keys server-side; deployed services use the platform's secret store. The official SDK supports its documented environment variables; the bundled client accepts its own explicit constructor arguments and does not mirror every SDK setting.

## Other decision models and fallbacks

Jev is the default. OpenRouter serves other decision models behind the same request shape, and each needs `OPENROUTER_API_KEY`. List the current models with `curl -s "https://openrouter.ai/api/v1/models?output_modalities=decisions"`. On December 28, 2026 the list had 54 entries from 22 vendors, among them `liquid/d1.3`, `cloudflare/clef-flash`, `google/gemini-decision-2`, and free models such as `perplexity/pplx-decider-v1.3:free`. The [Decisions guide](https://openrouter.ai/docs/guides/features/decisions) is OpenRouter's contract for these models.

- To use another model, pass `--model liquid/d1.3` to either helper, or `JevClient(model="liquid/d1.3")`.
- To add fallback models, repeat `--fallback-model`, pass `JevClient(fallback_models=[...])`, or set `JEVIFY_FALLBACK_MODELS=liquid/d1.3,cloudflare/clef-flash` in the environment or in `~/.config/jevify/.env`. A project env file cannot set the list. An empty value in the environment, or `--fallback-model ""`, turns the list off for one run.

The client asks each model in order. It moves to the next model when one returns no answers: a rejected request, a rate limit that outlasts the retries, or a network failure. HTTP 413 and 422 are the exception. They mean the request is too large or invalid, so the client stops and no other model receives it. A reply that answers only some questions is kept, and the missing questions stay unjudged. The result lists the models asked in `tried` when there was more than one, or when none answered. A model that no key can reach fails at startup with a message that names it.

Each request spends its retries on a model before the next one is asked, and the client does not remember that a provider is down. During an outage, put the working model first with `--model`, or lower `--retries` in `run_cases.py`. The cache stores each model's answer under that model, so a rerun asks the first model again before it reuses a fallback's answer.

On December 28, 2026 the bundled examples ran through OpenRouter on `typesafe/jev-1.16`, `liquid/d1.3`, and `cloudflare/clef-flash`, and each returned the expected answers. A free model returned HTTP 429 on its single attempt. Those runs show that the request shape works, not how accurate each model is. The other facts below come from OpenRouter's documentation. Check another model on your own data before you rely on it.

- **Authorization.** The vendor of every model in the list can receive the request state. Use the models the user named, or ask once. A fallback list in the user's environment is that choice.
- **Which model answered.** Every answered response has `model`, and the scan records it for each result and each printed row. OpenRouter reports a dated name such as `typesafe/jev-1.16-20261216` where TypeSafe reports `jev-1.16.0`. Pin a version: on December 28, 2026 `jev-latest` resolved to `jev-1.14.0` on TypeSafe and to Jev 1.16 on OpenRouter, so an alias can change version when a request fails over. Probabilities, scores, and confidence from two models are not on one scale. Rank and apply thresholds within one model, and validate thresholds for each model.
- **Question types.** Most decision models take Choice, Noul, and Score. Box needs Jev. A model that cannot serve one question rejects the whole request with HTTP 400, and the next model is asked.
- **Request size.** Context limits differ by model, and some are a few thousand tokens. OpenRouter documents that Clef and Clef Flash read about the first 2,000 tokens of text and drop the rest without an error. Read the model's `context_length` in the listing, then lower `--batch-size` and `--chunk-chars` to fit.
- **Refusals.** A model can answer one question with `{"type": "refusal"}`. Treat it as unjudged. The helpers do.
- **Optional fields.** `confidence` and `probabilities` are optional outside Jev. Read them with a default.
- **Question IDs.** Use 1 to 64 ASCII letters, digits, underscores, and hyphens. Every listed model accepts those.
- **Cost.** Prices differ by model, and the helpers' dollar estimates use Jev's price. For other models report `usage.cost`: the scan sums it as `returned_cost`, and `run_cases.py --json` prints it for each request.

## Batch for the actual workload

Ask independent questions over shared evidence together. State is billed once per request; instructions and criteria add tokens for every question. Additional questions can make better use of a request without another network round trip. Dependent stages still need new evidence or options before their next request.

Use a bounded pool for requests that remain. The bundled client reuses connections within worker threads and paces starts by request count. It does not enforce token throughput or coordinate with other clients using the account.

Rate limits are set per organization (tokens/s and requests/s) in the [developer console](https://console.typesafe.ai/rate-limits) (see [Models](https://docs.typesafe.ai/models), verified December 28, 2026). Plan for both token and request throughput. Compare quality across batch sizes as well as speed; even candidates sharing a query can influence one another through shared state.

Fit both context budgets: 64k tokens for state plus all questions, and 32k for state plus the longest question by default (pass `TypeSafe-Danger-Zone-Long-Context: true` to raise both to 262k tokens on 1.13/1.14/1.16). Retrieve focused evidence or split units when needed. The scanner uses a conservative serialized-byte sizing heuristic; the general request runner uses a rough character estimate. Neither is the provider's tokenizer. Measure actual usage, leave headroom, and handle validation errors explicitly.

Check the current model and account limits before relying on these values. Treat rates and batch sizes as workload settings, not permanent recommendations.

## Failures, retries, and caching

Treat failed requests, malformed answers, and missing answers as unjudged. Report partial coverage and use the task's fallback. Successful judgments should remain available when another batch fails. The scanner saves successful and unjudged source locations and exits nonzero on partial failure.

The official SDKs implement retries. For direct HTTP clients, follow current provider guidance for rate limits and overloads. The bundled client retries those responses with bounded backoff; its timeout applies per attempt, not to the entire workflow. Its compact implementation is a fallback, not full SDK parity. Use an end-to-end deadline where the user experience requires one.

For repeat work, the optional client cache hashes the request body. Pin the model version when caching or evaluating; an alias can change without changing the cache key. Changing source evidence or question meanings requires fresh judgments. Changing weights or display filters can reuse the same answers. Retain exact source locations and an input version so stale results cannot be applied to changed data.

## Report what ran

Record returned input tokens, resolved model versions, actual wall time, failures, and coverage. Request estimates and a dry run are preparation, not inference results. Returned usage from final successful responses may omit billed retry attempts; distinguish it from account-level billing.

For an explicitly requested comparison or a performance investigation, use [evaluation.md](evaluation.md). Ordinary execution proceeds on the default that Jev is the faster, cheaper choice for bulk semantic judgments, with source and behavior checks appropriate to the task. The [field notes](field-notes.md) offer hypotheses for debugging; their historical timings and small-case results are not guarantees for a new workload.
