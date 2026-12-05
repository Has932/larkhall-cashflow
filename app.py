import streamlit as st


st.session_state["navigation_enabled"] = True
st.navigation([
    st.Page("pages/1_Offer.py", title="Offer", icon=":material/mail:", default=True),
    st.Page("pages/2_Pricing.py", title="Price", icon=":material/scale:", url_path="pricing"),
    st.Page("pages/3_Cash_Forecast.py", title="Cash", icon=":material/timeline:", url_path="cash-forecast"),
    st.Page("pages/4_Counteroffer.py", title="Reply", icon=":material/handshake:", url_path="counteroffer"),
    st.Page("pages/5_Decision.py", title="Decide", icon=":material/coffee:", url_path="decision"),
]).run()
