# AGENTS.md

Instructions for AI coding agents working on `ngenicpy` (Python API client for Ngenic Tune and Ngenic Track).

## Project Overview

- **Repository**: `dotnetdummy/ngenicpy`
- **Type**: Python API wrapper for the Ngenic Tune v3 REST API (`https://app.ngenic.se/api/v3`), published to PyPI
- **Primary downstream consumer**: `dotnetdummy/ngenic-hass-platform` (Home Assistant custom integration)
- **HTTP client**: `httpx` (pinned in `pyproject.toml`)
- **Minimum Python version**: see `requires-python` in `pyproject.toml`
- **Build system**: `hatchling` (published automatically via `.github/workflows/publish.yml` on GitHub Release)

## Repository Layout

```text
ngenicpy/
├── __init__.py                  # Public exports (Ngenic, AsyncNgenic, ApiException, ClientException)
├── const.py                     # API_URL and API_PATH endpoint templates
├── exceptions.py                # NgenicException, ApiException, ClientException
├── ngenic.py                    # BaseClient, Ngenic (sync), AsyncNgenic (async), shared SSL context
└── models/
    ├── __init__.py              # Model exports (NgenicBase, Tune, Room, SetpointSchedule)
    ├── base.py                  # NgenicBase (HTTP requests, caching, error handling, JSON access)
    ├── tune.py                  # Tune model (rooms, nodes, setpoint_schedule)
    ├── room.py                  # Room model (update / async_update)
    ├── node.py                  # Node model, NodeType enum, measurements & status
    ├── node_status.py           # NodeStatus model (battery/radio percentages)
    ├── measurement.py           # Measurement model and MeasurementType enum
    └── setpoint_schedule.py     # SetpointSchedule model (away mode & custom schedules)
sample/
└── demo.py                      # Manual demo script (uses NGENIC_TOKEN env var)
tests/                           # Unit tests and mocks
```

## Coding & Architecture Guidelines

1. **Maintain sync and async API parity**
   - `Ngenic` (`httpx.Client`) and `AsyncNgenic` (`httpx.AsyncClient`) share `BaseClient` and model classes.
   - Public API methods provide both sync (`method`) and async (`async_method`) variants. Keep both variants consistent when adding or updating endpoints.

2. **Respect Ngenic API rate limits and caching**
   - Ngenic Tune nodes generally report data every 5 minutes, and the API enforces rate limits (`429 Too Many Requests` with `X-RateLimit-Reset`).
   - `NgenicBase` caches GET responses for `CACHE_INTERVAL = 5.0 * 60` seconds per instance. Preserve this caching behavior and the `invalidate_cache: bool = False` parameter on read methods.

3. **Keep SSL context initialization event-loop safe**
   - `SSL_CONTEXT_LOCAL_API` in `ngenicpy/ngenic.py` is created once at module import time (`_create_local_ssl_context()`) to prevent blocking-call warnings (`load_verify_locations`) inside Home Assistant's asyncio event loop. Do not move SSL context creation into client `__init__` or per-request paths.

4. **Preserve public API and downstream compatibility**
   - Downstream consumers (including `ngenic-hass-platform`) depend on existing model method signatures, `NgenicBase.__getitem__` raising `AttributeError` on missing keys, `MeasurementType` / `NodeType` enum values (with `_missing_` falling back to `UNKNOWN`), and exception types (`NgenicException`, `ApiException`, `ClientException`).
   - Do not introduce breaking changes to public interfaces, enum values, or exception semantics unless explicitly requested and approved in an issue.

5. **Handle HTTP errors and upstream quirks safely**
   - Request and HTTP failures are wrapped in `ClientException` via `NgenicBase._get_error` (which surfaces `429` `X-RateLimit-Reset`, server `message` fields, and `httpx.ConnectTimeout`).
   - `_async_request` retries once on `httpx.CloseError` to recover from closed connections; preserve this behavior.

6. **Do not bump version numbers**
   - Leave `version` in `pyproject.toml` untouched; releases and PyPI publishing are handled by the maintainer.

7. **Never commit secrets or local environment files**
   - Never commit API tokens (e.g. `NGENIC_TOKEN`), `.env` files, virtual environments, or build artifacts (`dist/`, `*.egg-info`).

8. **Keep changes minimal and focused**
   - Address only the specific issue being worked on. Avoid unrelated refactors, style-only rewrites, or broad formatting changes across untouched files.

## Contribution & PR Rules

- **Issue first**: Do not open pull requests without a linked GitHub issue. New features, refactors, and behavioral changes require a maintainer-approved issue before implementation.
- **No drive-by AI PRs**: Fully automated, unverified, or unsolicited PRs are not accepted.
- **Verify changes**: Verify changes with tests and/or against the live Ngenic API (e.g., `sample/demo.py` or a local consumer) and clearly document any limitations if hardware or API access is unavailable.
- See `CONTRIBUTING.md` for full contribution guidelines.
