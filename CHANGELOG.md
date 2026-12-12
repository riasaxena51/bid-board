# Changelog

## Unreleased
### Changed
- The web page and `samples/` now carry 14 fictional vendors (was 4), including incomplete and long-commitment cases. `quotes/` keeps the original 4 for the tests.

### Fixed
- `python compare.py quotes` (the README command) crashed with "min() iterable argument is empty". The sample quotes had no `.txt` extension, so none were loaded. They are now `quotes/*.txt`, and an empty folder gives a clear error instead of a traceback.
- A missing setup or monthly fee was counted as $0, so an incomplete quote could rank #1. Those quotes are now flagged and left out of the ranking. A quote that says "no setup fee" still counts as $0.
- A missing timeline was counted as 0 weeks (fastest). It now gets the lowest speed score.
- The CLI crashed when printing a missing value.
- A $0 monthly fee was overwritten by a later price line (`monthly or ...`). It is kept now.
- The Python version and the web page rounded differently (banker's rounding vs half-up). Both round half-up now.
- Code that failed on Python older than 3.12 (nested same-type quotes in an f-string).

### Added
- CSV import (`vendor,setup_fee,monthly_fee,timeline_weeks,contract_months,support`) in the CLI, the Streamlit app and the web page. Bad rows are reported by row number; good rows still load.
- CLI flags: `--months`, `--weights 50,30,20`, `--json`. Exit code 2 on bad input.
- Validation of the model's reply in LLM mode (code fences, wrong types, negatives, non-whole numbers), a 30-second timeout, and a fallback to the rule-based parser.
- Tests: 45 Python tests and 26 JavaScript tests that share one set of cases (`tests/fixtures/cases.json`), so the web page and the Python code must agree. GitHub Actions runs them on Python 3.10–3.13 and Node 20, plus `ruff`.
