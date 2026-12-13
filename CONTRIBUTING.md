# Contributing to `ngenicpy`

Thank you for your interest in contributing to `ngenicpy`! To keep maintenance manageable and reviews focused, please follow these guidelines before opening a pull request.

## 1. Open an Issue First

Every pull request must be linked to a GitHub issue.

- **New features, refactors, and behavioral changes**: Please open an issue first and **wait for maintainer approval** before spending time on a pull request. Unsolicited PRs for unapproved features or large refactors may be closed without review.
- **Small bug fixes and documentation updates**: You do not need to wait for approval, but please still open (or reference) an issue describing the bug or gap so the context is tracked.

Link the issue in your PR description using `Fixes #123` or `Closes #123`.

## 2. Policy on AI-Generated Pull Requests

Fully AI-generated, unsolicited "drive-by" pull requests are **not accepted** and will be closed.

If you use AI tools to help draft code:
- You are responsible for understanding every line you submit.
- You must follow the issue-first process above.
- You must verify the change yourself before opening the PR.

## 3. Guidelines for Pull Requests

- **Keep PRs focused**: One issue per pull request. Avoid unrelated formatting changes or drive-by refactors in untouched files.
- **Do not bump the version**: Leave `version` in `pyproject.toml` unchanged—version bumps and PyPI releases are handled by the maintainer.
- **Maintain sync and async parity**: Keep sync (`Ngenic` / `method`) and async (`AsyncNgenic` / `async_method`) interfaces consistent when adding or modifying API methods.
- **Preserve backward compatibility**: `ngenicpy` is used by `ngenic-hass-platform` (Home Assistant) and other consumers. Avoid breaking existing method signatures, model behaviors, `MeasurementType`/`NodeType` enum values, or exception types unless explicitly agreed in the linked issue.
- **Respect API rate limits and caching**: Ngenic nodes report every ~5 minutes and the API enforces rate limits (`429 Too Many Requests`). Preserve the built-in 5-minute GET cache (`CACHE_INTERVAL`) and `invalidate_cache` support.
- **Verify your changes**: Test your changes (e.g., unit tests, `sample/demo.py` with `NGENIC_TOKEN`, or against a downstream consumer like Home Assistant) and document how you verified them in the PR description.

## 4. Reporting Bugs

When opening a bug report, please include:
- Python version and `ngenicpy` version
- Whether you are using sync (`Ngenic`) or async (`AsyncNgenic`), and if used via Home Assistant (`ngenic-hass-platform`)
- Clear steps or a minimal code snippet to reproduce
- Full traceback / debug logs (with your Ngenic API token redacted)

To enable debug logging in Python:

```python
import logging

logging.basicConfig(level=logging.DEBUG)
logging.getLogger("ngenicpy").setLevel(logging.DEBUG)
```
