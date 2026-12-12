# AI Vendor Quote Comparison

A small tool that reads vendor quotes (plain text or CSV), extracts price, timeline, contract term, and support level, then ranks the vendors side by side with a weighted score. I built it to mirror a real small-business problem: comparing quotes from several AI firms that all describe pricing differently.

## Run it
```bash
python compare.py samples                        # 14 sample vendors, 12-month window
python compare.py samples 3                      # 3-month window
python compare.py quotes 36                      # the original 4-vendor walk-through
python compare.py quotes.csv --months 24         # one CSV file
python compare.py quotes --weights 10,80,10      # cost, speed, support
python compare.py quotes --json                  # machine-readable output
streamlit run app.py                             # optional upload UI
open index.html                                  # no-install web version
```
Exit code is 0 on success and 2 on bad input (missing folder, no quotes, bad weights).

Set `ANTHROPIC_API_KEY` to use Claude to read messy, free-form quotes. The model's reply is checked (valid JSON, right types, no negatives); if it fails or times out, the rule-based parser is used instead. Without a key, the rule-based parser handles common wording.

### CSV format
First row is the header. Only `vendor` is required; blank cells mean "not given".
```
vendor,setup_fee,monthly_fee,timeline_weeks,contract_months,support
Alpha Co,"$10,000",500,8,12,"24/7 chat"
```
A bad row (negative or non-numeric number, missing vendor) is reported by row number and skipped; the rest still load.

## How it works
1. `extract.py` turns each quote into fields (setup fee, monthly fee, weeks, contract months, support). In LLM mode the model must return null instead of guessing.
2. `compare.py` computes total cost (setup + monthly x window) and scores each vendor: 50% cost, 30% speed, 20% support. Weights are my assumptions; change them with `--weights` or the sliders. Scores round half-up.
3. **Incomplete quotes are not ranked.** If a setup or monthly fee is missing, the vendor is listed as incomplete with a flag, not scored as if the fee were $0. "No setup fee" in the text does count as $0. A missing timeline gets the lowest speed score.
4. It also flags commitments longer than the comparison window so a person checks them by hand.

## Tests
```bash
pip install -r requirements-dev.txt
python -m pytest        # Python
node --test   # web page (Node 20+)
```
`tests/fixtures/cases.json` holds the expected results, worked out by hand. Both suites run the same cases, so the Python code and the web page cannot disagree without a test failing. GitHub Actions runs both on every push.

## Findings from the sample data (fictional vendors)
- `samples/` holds 14 fictional vendors: some with no setup fee, one missing a price, one missing a timeline, and four with commitments longer than 12 months. The cheapest vendor over 3 months (Quill & Co, $10,200) is not the cheapest over 12 months (Pinecrest, $28,200), because ongoing fees add up. The comparison window matters.
- `quotes/` is the smaller 4-vendor set used in the tests: Northwind is cheapest at 12 months, CedarML at 36.
- All vendors are made up. For real data, export quotes to a CSV with the columns above and load it.

## Limitations
- The rule-based parser only knows common phrasing; unusual quotes need LLM mode.
- Support scoring is a simple keyword check.
- Dollar amounts need a `$` in text quotes. A vendor name containing " - " is cut at that point.
- No saved history or login; everything runs on the quotes you load each time.
- Sample quotes are made up.

## How I built it
Built with Claude (an AI assistant). I wrote the requirements, chose the scoring approach, tested it against the sample quotes, and reviewed the output by hand.
