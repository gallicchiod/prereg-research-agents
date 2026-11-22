# Contributing

- Install with `pip install -e ".[test]"` and run `python -m pytest -q`; everything must be green.
- Keep the package pure Python with numpy and pandas only. Public functions need docstrings and type hints.
- Fail loudly: raise on missing or inconsistent input; do not add silent fallbacks.
- No market data, no real cost figures without a source URL and consultation date, no credentials, no personal
  paths. Examples must run on synthetic data.
- A bug fix comes with a regression test (see the Holm ties test for the pattern).
- Changes to a statistical default (thresholds, null scheme) go in the changelog with the reason.
- Plugin changes: run `claude plugin validate . --strict` and load the plugin with `claude --plugin-dir .`.
