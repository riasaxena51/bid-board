"""Optional Streamlit UI: streamlit run app.py"""
import streamlit as st
import pandas as pd

from compare import add_scores, flags
from extract import extract

st.title("AI Vendor Quote Comparison")
st.caption("Upload vendor quotes (.txt). Extracts price, timeline, term, and support, then ranks them.")
files = st.file_uploader("Vendor quotes", type="txt", accept_multiple_files=True)
if files:
    rows = add_scores([extract(f.read().decode("utf-8"), f.name) for f in files])
    st.dataframe(pd.DataFrame(rows))
    for msg in flags(rows):
        st.warning(msg)
