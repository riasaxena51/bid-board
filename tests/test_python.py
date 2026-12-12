"""Python side of the shared test cases (tests/fixtures/cases.json).

The same file is run against the web page by tests/js/parity.test.mjs, so the
two versions cannot drift apart without a test failing.
"""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import compare  # noqa: E402
import csv_import  # noqa: E402
import extract  # noqa: E402

with open(os.path.join(os.path.dirname(__file__), "fixtures", "cases.json"), encoding="utf-8") as f:
    CASES = json.load(f)


@pytest.mark.parametrize("case", CASES["extraction"], ids=lambda c: c["name"])
def test_extraction(case):
    assert extract.extract_rules(case["text"]) == case["expected"]


@pytest.mark.parametrize("case", CASES["scoring"], ids=lambda c: c["name"])
def test_scoring(case):
    rows = [extract.extract_rules(t) for t in case["texts"]]
    before = json.dumps(rows, sort_keys=True)
    result = compare.rank(rows, case["months"], case["weights"])
    exp = case["expected"]
    assert [(r["vendor"], r["total_cost"], r["score"]) for r in result["ranked"]] == \
        [(r["vendor"], r["total_cost"], r["score"]) for r in exp["ranked"]]
    assert [r["vendor"] for r in result["incomplete"]] == exp["incomplete"]
    assert (result["cheapest"]["vendor"] if result["cheapest"] else None) == exp["cheapest"]
    assert result["flags"] == exp["flags"]
    assert json.dumps(rows, sort_keys=True) == before, "rank() must not change its input"


@pytest.mark.parametrize("case", CASES["csv"], ids=lambda c: c["name"])
def test_csv(case):
    rows, errors = csv_import.rows_from_csv(case["text"])
    assert rows == case["rows"]
    assert errors == case["errors"]


# ---- behaviour the README promises -------------------------------------------------

def _samples():
    return compare.load(os.path.join(os.path.dirname(os.path.dirname(__file__)), "quotes"))


def test_cheapest_vendor_depends_on_the_window():
    rows = _samples()
    assert compare.rank(rows, 12)["cheapest"]["vendor"] == "Northwind AI Studio"
    assert compare.rank(rows, 36)["cheapest"]["vendor"] == "CedarML Consulting"


def test_missing_fee_never_wins():
    rows = _samples() + [extract.extract_rules("Cheap Co - Quote\nMonthly: $1 per month\nTimeline: 1 weeks")]
    result = compare.rank(rows, 12)
    assert "Cheap Co" not in [r["vendor"] for r in result["ranked"]]
    assert result["cheapest"]["vendor"] != "Cheap Co"


def test_no_quotes_does_not_crash():
    result = compare.rank([], 12)
    assert result["ranked"] == [] and result["cheapest"] is None


# ---- command line -------------------------------------------------------------------

def test_cli_runs_the_readme_commands(capsys):
    assert compare.main(["quotes"]) == 0
    assert "Northwind AI Studio" in capsys.readouterr().out
    assert compare.main(["quotes", "36"]) == 0
    assert "CedarML Consulting" in capsys.readouterr().out


def test_cli_json_and_weights(capsys):
    assert compare.main(["quotes", "--months", "12", "--weights", "10,80,10", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ranked"][0]["vendor"] == "Orbit Automation"


def test_cli_errors_are_messages_not_tracebacks(capsys, tmp_path):
    assert compare.main([str(tmp_path / "missing")]) == 2
    assert "not found" in capsys.readouterr().err
    assert compare.main([str(tmp_path)]) == 2  # empty folder
    assert "no quotes found" in capsys.readouterr().err
    assert compare.main(["quotes", "0"]) == 2


def test_cli_prints_incomplete_quotes_without_crashing(capsys, tmp_path):
    (tmp_path / "a.txt").write_text("A Co - Quote\nSupport: email\n")
    assert compare.main([str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "incomplete" in out and "FLAG: A Co: missing" in out


def test_cli_reads_csv_and_reports_bad_rows(capsys, tmp_path):
    p = tmp_path / "q.csv"
    header = "vendor,setup_fee,monthly_fee,timeline_weeks,contract_months,support"
    p.write_text(header + "\nOK Co,100,10,4,12,email\nBad Co,-1,10,4,12,email\n")
    assert compare.main([str(p)]) == 0
    captured = capsys.readouterr()
    assert "OK Co" in captured.out
    assert 'IMPORT: row 3: setup_fee must not be negative (got "-1")' in captured.err


@pytest.mark.parametrize("text", ["abc", "1,2", "1,2,-3"])
def test_bad_weights_are_rejected(text):
    with pytest.raises(SystemExit):
        compare.build_parser().parse_args(["quotes", "--weights", text])


# ---- LLM output handling (no network: the model reply is a string) ------------------

GOOD = '{"vendor":"V","setup_fee":100,"monthly_fee":null,"timeline_weeks":4,"contract_months":12,"support":"email"}'


def test_llm_reply_with_code_fence_is_accepted():
    row = extract.parse_llm_json("```json\n" + GOOD + "\n```")
    assert row["vendor"] == "V" and row["monthly_fee"] is None and row["timeline_weeks"] == 4


@pytest.mark.parametrize("reply", [
    "I could not read it",
    '{"vendor":"V","setup_fee":"100"}',
    '{"vendor":"V","setup_fee":-5}',
    '{"vendor":"V","timeline_weeks":4.5}',
    '{"vendor":"","setup_fee":1}',
    '{"vendor":"V","setup_fee":true}',
    "{not json}",
    None,
])
def test_bad_llm_replies_are_rejected(reply):
    with pytest.raises(extract.ExtractionError):
        extract.parse_llm_json(reply)


def test_extract_falls_back_to_rules_when_the_model_fails(monkeypatch, capsys):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")

    def boom(text, timeout=30):
        raise extract.ExtractionError("bad reply")

    monkeypatch.setattr(extract, "extract_llm", boom)
    row = extract.extract("Q Co - Quote\nSetup fee: $5 one-time\nMonthly fee: $2 per month\n")
    assert row["setup_fee"] == 5 and row["monthly_fee"] == 2
    assert "using rules" in capsys.readouterr().out


# ---- the 14-vendor demo set in samples/ ----------------------------------------------

def _demo():
    return compare.load(os.path.join(os.path.dirname(os.path.dirname(__file__)), "samples"))


def test_demo_set_ranks_13_and_holds_back_1():
    result = compare.rank(_demo(), 12)
    assert len(result["ranked"]) == 13
    assert [r["vendor"] for r in result["incomplete"]] == ["Maple Ridge Systems"]
    assert result["cheapest"]["vendor"] == "Pinecrest Analytics"
    assert result["cheapest"]["total_cost"] == 28200


def test_demo_set_cheapest_changes_with_the_window():
    assert compare.rank(_demo(), 3)["cheapest"]["vendor"] == "Quill & Co"
    assert compare.rank(_demo(), 12)["cheapest"]["vendor"] == "Pinecrest Analytics"


def test_demo_set_flags_every_long_commitment_and_the_missing_timeline():
    flags = compare.rank(_demo(), 12)["flags"]
    for vendor in ("Bluefin Labs", "Lumen Insights", "Copperline Solutions", "Ironwood Group"):
        assert any(f.startswith(vendor + ": ") and "commitment is longer" in f for f in flags)
    assert "Tidepool Labs: missing timeline_weeks. Check the quote by hand." in flags
