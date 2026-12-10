# AI Vendor Quote Comparison

A small tool that reads vendor quotes (plain text), extracts price, timeline, contract term, and support level, then ranks the vendors side by side with a weighted score. I built it to mirror a real small-business problem: comparing quotes from several AI firms that all describe pricing differently.

## Run it
```bash
python compare.py quotes        # 12-month comparison
python compare.py quotes 36     # 36-month comparison
streamlit run app.py            # optional upload UI
```
Set `ANTHROPIC_API_KEY` to use Claude to extract fields from messy, free-form quotes. Without a key, a rule-based parser handles common wording.

## How it works
1. `extract.py` turns each quote into fields (setup fee, monthly fee, weeks, contract months, support). In LLM mode the model must return null instead of guessing.
2. `compare.py` computes total cost over a chosen window and scores each vendor: 50% cost, 30% speed, 20% support. Weights are my assumptions and are easy to change.
3. It flags missing fields and commitments longer than the comparison window so a person checks them by hand.

## Findings from the sample data (fictional vendors)
- The cheapest vendor over 12 months is not the cheapest over 36 months, because ongoing fees dominate over time. The comparison window matters.

## Limitations
- The rule-based parser only knows common phrasing; unusual quotes need LLM mode.
- Support scoring is a simple keyword check.
- Sample quotes are made up. This is a prototype, not a production system.

## How I built it
Built with Claude (an AI assistant). I wrote the requirements, chose the scoring approach, tested it against the sample quotes, and reviewed the output by hand.
