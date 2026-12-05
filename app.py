import streamlit as st


st.navigation([
    st.Page("pages/1_Offer.py", title="Understand the offer", default=True),
    st.Page("pages/2_Pricing.py", title="Price the order", url_path="pricing"),
    st.Page("pages/3_Cash_Forecast.py", title="Forecast the cash gap", url_path="cash-forecast"),
    st.Page("pages/4_Counteroffer.py", title="Negotiate payment terms", url_path="counteroffer"),
    st.Page("pages/5_Decision.py", title="Deal or no deal?", url_path="decision"),
]).run()
