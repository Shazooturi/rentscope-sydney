import streamlit as st

st.title("RentScope Sydney")
st.write("Setup test: Streamlit is working.")

ask, dashboard, estimate = st.tabs(["Ask", "Dashboard", "Rent estimate"])
with ask:
    st.write("Questions in plain English will go here.")
with dashboard:
    st.write("Rent trend charts will go here.")
with estimate:
    st.write("The rent estimator will go here.")