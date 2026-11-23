import streamlit as st

f = st.file_uploader("PDF", type=["pdf"])
if f:
    st.write(st.__version__)
    st.pdf(f.getvalue(), height=600)