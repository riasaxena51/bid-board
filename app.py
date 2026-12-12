"""Optional Streamlit UI: streamlit run app.py"""
import pandas as pd
import streamlit as st

from compare import DEFAULT_WEIGHTS, rank
from csv_import import rows_from_csv
from extract import extract

st.title("AI Vendor Quote Comparison")
st.caption("Upload vendor quotes (.txt, or one .csv). Extracts price, timeline, term, and support, then ranks them. "
           "A quote with a missing setup or monthly fee is flagged and left out of the ranking.")

months = st.slider("Comparison window (months)", 3, 48, 12)
c1, c2, c3 = st.columns(3)
weights = {
    "cost": c1.slider("Cost weight", 0, 100, int(DEFAULT_WEIGHTS["cost"] * 100)),
    "speed": c2.slider("Speed weight", 0, 100, int(DEFAULT_WEIGHTS["speed"] * 100)),
    "support": c3.slider("Support weight", 0, 100, int(DEFAULT_WEIGHTS["support"] * 100)),
}
files = st.file_uploader("Vendor quotes", type=["txt", "csv"], accept_multiple_files=True)

rows, notes = [], []
for f in files or []:
    text = f.read().decode("utf-8", errors="replace")
    if f.name.lower().endswith(".csv"):
        csv_rows, errors = rows_from_csv(text)
        rows += csv_rows
        notes += [f"{f.name}: {e}" for e in errors]
    else:
        rows.append(extract(text, f.name))

if rows:
    result = rank(rows, months, weights)
    if result["cheapest"]:
        c = result["cheapest"]
        st.subheader(f"Lowest total cost over {months} months: {c['vendor']} (${c['total_cost']:,.0f})")
    if result["ranked"]:
        st.dataframe(pd.DataFrame(result["ranked"]))
    if result["incomplete"]:
        st.markdown("**Not ranked (missing a price)**")
        st.dataframe(pd.DataFrame(result["incomplete"]).drop(columns=["total_cost", "score"]))
    for msg in result["flags"]:
        st.warning(msg)
    for msg in notes:
        st.warning("Import: " + msg)
elif notes:
    for msg in notes:
        st.warning("Import: " + msg)
