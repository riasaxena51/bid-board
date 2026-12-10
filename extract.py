"""Extract structured fields from a vendor quote.

Two modes:
  1. LLM mode (if ANTHROPIC_API_KEY is set): asks Claude to return JSON.
  2. Rule-based fallback: regular expressions for common quote wording.
"""
import json
import os
import re

FIELDS = ["vendor", "setup_fee", "monthly_fee", "timeline_weeks", "contract_months", "support"]


def _money(text):
    m = re.search(r"\$\s?([\d,]+(?:\.\d+)?)", text)
    return float(m.group(1).replace(",", "")) if m else None


def extract_rules(text, filename=""):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    vendor = re.split(r"\s+-\s+", lines[0])[0] if lines else filename
    setup = monthly = weeks = months = None
    support = ""
    for line in lines[1:]:
        low = line.lower()
        if support == "" and low.startswith("support"):
            support = line.split(":", 1)[-1].strip()
        elif re.search(r"/\s?month|per month|monthly|retainer|subscription|hosting", low):
            monthly = monthly or _money(line)
        elif re.search(r"setup|implementation|one-time", low):
            setup = setup or _money(line)
        m = re.search(r"(\d+)\s*weeks?", low)
        if m and weeks is None:
            weeks = int(m.group(1))
        m = re.search(r"(\d+)\s*months?", low)
        if m and re.search(r"contract|term|commitment|length", low):
            months = int(m.group(1))
    return {"vendor": vendor, "setup_fee": setup, "monthly_fee": monthly,
            "timeline_weeks": weeks, "contract_months": months, "support": support}


def extract_llm(text):
    import anthropic  # pip install anthropic
    client = anthropic.Anthropic()
    prompt = (
        "Extract these fields from the vendor quote below and reply with JSON only: "
        f"{FIELDS}. Use numbers (no currency symbols) for setup_fee, monthly_fee, "
        "timeline_weeks, contract_months. Use null if a field is missing; never guess.\n\n" + text
    )
    msg = client.messages.create(model=os.environ.get("CLAUDE_MODEL", "claude-sonnet-4-5"),
                                 max_tokens=500, messages=[{"role": "user", "content": prompt}])
    return json.loads(msg.content[0].text)


def extract(text, filename=""):
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            return extract_llm(text)
        except Exception as e:  # fall back so the tool always works
            print(f"[warn] LLM extraction failed ({e}); using rules.")
    return extract_rules(text, filename)
