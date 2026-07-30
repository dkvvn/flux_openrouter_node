# AGENTS.md — Flux OpenRouter Custom Node

## Scope

This package is a ComfyUI custom node that calls OpenRouter’s image API and returns a native ComfyUI `IMAGE`. Follow the parent ComfyUI instructions too; this file adds package-specific rules.

The OpenRouter request is the extension’s intended network behavior. Network access must occur only during explicit node execution—never during import, registration, schema discovery, tests, startup, or background activity. Do not add telemetry, update checks, or unrelated requests.

## Current state

This remains a V1 cookiecutter scaffold. Replace `Example` directly and update tests, dependencies, and README with the implementation.

## Design rules

- Keep the node narrow: prompt/configuration in, one generated image out.
- Do not save files; return an `IMAGE` and let Preview/Save Image own display and persistence.
- Do not mark it `OUTPUT_NODE` merely because it calls an API.
- Keep imports and registration free of API calls, file writes, and expensive initialization.
- Prefer `OPENROUTER_API_KEY` from the ComfyUI process environment.
- Never log, serialize, cache, return, or embed the key in workflow/image metadata.
- Do not expose the key as a widget by default: widget values are saved in workflow JSON and may enter PNG metadata.
- Generation can cost money. Never submit speculative requests or silently retry ambiguous failures.
- Do not retain prompts, response bytes, images, tensors, or credentials in global/class state.

## ComfyUI API contract

The scaffold uses V1. Keep V1 unless migration is explicitly requested; do not mix V1 and V3 registration for one node.

A V1 node must have:

- `INPUT_TYPES` as a classmethod with `required` and, when needed, `optional`/`hidden` mappings.
- `RETURN_TYPES = ("IMAGE",)`; preserve the trailing comma.
- `FUNCTION` matching the execution method.
- A stable package category such as `OpenRouter/image`.
- A globally unique, stable mapping key such as `FluxOpenRouterGenerate`.
- An execution return tuple matching output count and order exactly.

Optional inputs may be omitted when unconnected, so execution arguments need defaults.

Migrate to V3 only deliberately: verify the minimum ComfyUI version, use a tested numbered `comfy_api` release, return `io.NodeOutput`, and register through `ComfyExtension`. V3 nodes are stateless. Do not migrate as unrelated cleanup.

Published IDs, inputs, and outputs are workflow API. Add optional inputs with safe defaults; never reorder widgets or reuse IDs incompatibly. Run node-diff.

## Node surface

Start small:

- `prompt`: required multiline `STRING`, non-empty after trimming.
- `model`: a documented OpenRouter image-model slug. Use a string or local list; never fetch choices during schema evaluation.
- Add only controls supported by that exact endpoint/model, such as `aspect_ratio`, `resolution`, `quality`, or `output_format`.
- Prefer a supported user-controlled `seed`. Otherwise use an explicit nonce/cache-buster so another paid generation is intentional.
- Return one output named `image`.

Capabilities vary by model. Start with one image per request. For later batching, stack only equal-sized images and distinguish a batch from a ComfyUI list.

## OpenRouter integration

Use the current dedicated image API:

- `POST https://openrouter.ai/api/v1/images`
- Model discovery: `GET https://openrouter.ai/api/v1/images/models`
- `Authorization: Bearer <key>`
- `Content-Type: application/json`
- Non-streaming results: `data[]` entries with `b64_json` and `media_type`

Treat model endpoint capabilities as authoritative. Send only applicable, non-empty fields. Keep the production host fixed; a user-controlled base URL can leak credentials or enable SSRF. Mock transport in tests instead.

Read `OPENROUTER_API_KEY` at execution time. If absent, fail before transport with an actionable message. Never include complete headers, prompts, base64 data, or unbounded response bodies in errors.

Set explicit connect/read timeouts. A timed-out POST may still have been accepted and charged, so do not automatically retry connection resets, read timeouts, or ambiguous failures. Do not retry `400`, `401`, `402`, or `403`. Surface `Retry-After` for `429`/`503`; any paid-POST retry must be explicit, bounded, and justified. Never switch models/providers without user consent.

Map common statuses clearly:

- `400`: invalid request/image
- `401`: invalid or disabled key
- `402`: insufficient credits/spending limit
- `403`: permission, moderation, or guardrail rejection
- `408`: timeout
- `429`: rate limit
- `502`: model/provider failure or invalid provider response
- `503`: no eligible provider available

## Image conversion

Validate the JSON shape and require a non-empty `data` list. For each expected image:

1. Require string `b64_json` and a supported raster `media_type`.
2. Decode base64 strictly and reject malformed or unexpectedly large payloads.
3. Decode from `io.BytesIO` with Pillow.
4. Apply EXIF orientation when relevant and convert explicitly to RGB.
5. Convert to a NumPy array normalized to `[0, 1]`.
6. Produce a CPU `torch.float32` tensor shaped `[1, H, W, 3]`.
7. Return `(image,)` in V1 or `io.NodeOutput(image)` in V3.

ComfyUI `IMAGE` is BHWC, not BCHW. Request PNG initially. Reject unsupported formats such as SVG clearly; do not execute SVG, follow external URLs, or fetch resources from provider output.

## Validation and caching

Use schema bounds/enums for UI guidance and validate again at the API boundary. V1 `VALIDATE_INPUTS` sees constants only; connected values require runtime checks. Avoid `**kwargs` there because it skips default validation broadly.

ComfyUI caches outputs. Identical effective inputs may reuse the prior image without another API call. Prefer seed/nonce inputs for explicit cache invalidation. Do not return `True` from V1 `IS_CHANGED`; it does not mean “always changed.” Avoid `float("NaN")` always-rerun behavior because it can cause surprise spend.

## Structure and dependencies

- Root `__init__.py`: registration/exports only.
- `nodes.py`: schema and thin orchestration.
- Add at most one focused transport/codec module if separation is useful.
- `web/`: only supported frontend code or node docs.

Declare direct runtime imports in `[project].dependencies`; do not rely on incidental ComfyUI packages. Use one HTTP stack and prefer a small direct API call over an unofficial SDK.

Avoid unnecessary JavaScript. Use supported extension APIs and `WEB_DIRECTORY`; never copy into core or expose the key in browser code. Preserve headless workflows.

## Tests

Normal tests and CI must never call OpenRouter or spend credits. Mock the smallest HTTP boundary and use an in-memory tiny PNG fixture.

Cover:

- Registration and node metadata.
- Exact endpoint, method, payload, and sanitized Bearer handling.
- Missing key fails before transport.
- No request during import/schema evaluation.
- PNG conversion gives `float32`, `[1,H,W,3]`, and values in `[0,1]`.
- RGB/RGBA/grayscale behavior.
- Timeouts and statuses `400/401/402/403/429/502/503`.
- Non-JSON responses, empty data, bad base64/image bytes, and unsupported media.
- No secret in logs/exceptions.
- No hidden retry of paid POSTs.

Live tests must be skipped by default, require explicit opt-in, never run in CI, and warn that they spend credits.

## Development and release

Run:

```bash
python -m pip install -e ".[dev]"
python -m ruff check .
python -m ruff format --check .
python -m pytest
python -m mypy .
pre-commit run --all-files
```

README must explain key setup, cost/privacy implications, supported models/options, caching, and troubleshooting. Example workflows belong in `example_workflows/` and must contain no key, personal data, or absolute paths.

Keep semantic versions and Registry metadata accurate. Runtime dependencies belong in `[project].dependencies`; dev tools belong in the dev extra. Publish only after tests, lint, typing, and node-diff pass. Registry credentials belong only in `REGISTRY_ACCESS_TOKEN` or the local publishing prompt.

## References

- ComfyUI custom nodes: https://docs.comfy.org/custom-nodes/overview
- V1 properties: https://docs.comfy.org/custom-nodes/backend/server_overview
- Lifecycle/registration: https://docs.comfy.org/custom-nodes/backend/lifecycle
- Datatypes/images: https://docs.comfy.org/custom-nodes/backend/datatypes
- V3 migration: https://docs.comfy.org/custom-nodes/v3_migration
- Registry publishing: https://docs.comfy.org/registry/publishing
- OpenRouter image API: https://openrouter.ai/docs/guides/overview/multimodal/image-generation
- OpenRouter auth/errors/limits: https://openrouter.ai/docs/api_reference/authentication
