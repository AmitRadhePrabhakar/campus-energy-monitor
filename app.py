"""OPTIONAL dashboard:  streamlit run app.py"""
import streamlit as st
from main import run_pipeline

st.set_page_config(page_title="Campus Energy Monitor", layout="wide")
st.title("Campus Energy Monitor")

uploaded = st.sidebar.file_uploader("Upload hourly CSV (timestamp, building, kwh)", type="csv")
mode = st.sidebar.radio("Threshold mode", ["Percentile per building", "Fixed kWh"])
if mode == "Fixed kWh":
    threshold, percentile = st.sidebar.number_input("Threshold (kWh)", value=150.0), 95
else:
    threshold, percentile = None, st.sidebar.slider("Percentile", 80, 99, 95)

path = "data/sample.csv"
if uploaded is not None:
    path = "output/_uploaded.csv"
    with open(path, "wb") as f:
        f.write(uploaded.getbuffer())

try:
    res = run_pipeline(path, threshold, percentile)
except Exception as e:
    st.error(f"Could not process file: {e}")
    st.stop()

c1, c2 = st.columns(2)
c1.image("output/ranking_bar.png")
c2.image("output/hourly_heatmap.png")
st.subheader("Data quality issues caught")
st.dataframe(res["issues"], use_container_width=True)
st.subheader("Threshold violations")
st.dataframe(res["violations"], use_container_width=True)
st.subheader("Report")
st.markdown(res["report"])
