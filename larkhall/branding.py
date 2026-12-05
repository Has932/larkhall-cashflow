import streamlit as st


def wordmark():
    st.markdown("""
        <style>
        .larkhall-brand {border-bottom:1px solid #d9c6b0;color:#684731;padding:.1rem 0 .8rem;
            margin-bottom:.35rem;font-size:.75rem;font-weight:750;letter-spacing:.14em;text-transform:uppercase}
        [data-testid="stMetric"] {background:#f7eee2;border:1px solid #e4d4c1;
            border-radius:.65rem;padding:.85rem 1rem}
        [data-testid="stMetricLabel"], [data-testid="stMetricLabel"] p {white-space:normal}
        .larkhall-update {padding:.55rem .75rem;border-left:3px solid #a2612b;color:#563a25;
            animation:larkhall-highlight 1.2s ease-out both}
        @keyframes larkhall-highlight {from {background:#ecd2ad} to {background:transparent}}
        @media (prefers-reduced-motion:reduce) {.larkhall-update {animation:none}}
        </style>
        <div class="larkhall-brand">Larkhall Coffee Roasters</div>
        """, unsafe_allow_html=True)
