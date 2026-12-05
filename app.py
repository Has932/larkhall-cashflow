import streamlit as st


st.navigation([
    st.Page("pages/1_Offer.py", title="Understand the offer", icon=":material/mail:", default=True),
    st.Page("pages/2_Pricing.py", title="Price the order", icon=":material/scale:", url_path="pricing"),
    st.Page("pages/3_Cash_Forecast.py", title="Forecast the cash gap", icon=":material/timeline:", url_path="cash-forecast"),
    st.Page("pages/4_Counteroffer.py", title="Negotiate payment terms", icon=":material/handshake:", url_path="counteroffer"),
    st.Page("pages/5_Decision.py", title="Deal or no deal?", icon=":material/coffee:", url_path="decision"),
]).run()
