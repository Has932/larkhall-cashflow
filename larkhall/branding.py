import streamlit as st


def wordmark():
    st.markdown("""
        <style>
        .larkhall-brand {border-bottom:1px solid #d9c6b0;color:#684731;padding:.1rem 0 .8rem;
            margin-bottom:.35rem;font-size:.75rem;font-weight:750;letter-spacing:.14em;text-transform:uppercase}
        [data-testid="stMetric"] {background:#f7eee2;border:1px solid #e4d4c1;
            border-radius:.65rem;padding:.85rem 1rem}
        [data-testid="stMetricLabel"], [data-testid="stMetricLabel"] p {white-space:normal}
        .larkhall-update {padding:.55rem .75rem;border-left:3px solid #a2612b;color:#563a25}
        .larkhall-flash {animation:larkhall-highlight 320ms ease-out both}
        @keyframes larkhall-highlight {from {background:#ecd2ad} to {background:transparent}}
        .larkhall-receipt-track {height:1.25rem;position:relative;margin:.35rem 0}
        .larkhall-receipt-track::before {content:"";position:absolute;inset:calc(50% - 1px) 0 auto;
            height:2px;background:#dac6af}
        .larkhall-receipt-dot, .larkhall-receipt-ghost {position:absolute;top:50%;width:13px;height:13px;
            border-radius:50%;transform:translate(-50%,-50%)}
        .larkhall-receipt-dot {left:var(--to);background:#235e4c;border:2px solid #fffaf2}
        .larkhall-receipt-ghost {background:#fffaf2;border:2px dashed #9a806f;width:19px;height:19px}
        .larkhall-slide {animation:larkhall-slide 320ms ease-in-out}
        @keyframes larkhall-slide {from {left:var(--from)} to {left:var(--to)}}
        .larkhall-receipt-labels {display:flex;justify-content:space-between;flex-wrap:wrap;gap:.25rem 1rem;
            font-size:.875rem;color:#563a25}
        ul.larkhall-spend-bars {list-style:none;margin:.35rem 0;padding:0}
        .larkhall-spend-bars li {display:grid;align-items:center;grid-template-columns:5.5rem minmax(0,1fr) auto;
            gap:.55rem;margin:.5rem 0;font-size:.875rem}
        .larkhall-spend-bars strong {font-variant-numeric:tabular-nums;text-align:right;min-width:5.65rem}
        .larkhall-bar-track {background:#f2e7d8;border-radius:.25rem;overflow:hidden}
        .larkhall-bar-fill {display:block;background:#8b5536;height:.75rem;border-radius:.25rem;width:var(--to)}
        .larkhall-resize {animation:larkhall-resize 320ms ease-in-out}
        @keyframes larkhall-resize {from {width:var(--from)} to {width:var(--to)}}
        @media (prefers-reduced-motion:reduce) {
            .larkhall-flash,.larkhall-slide,.larkhall-resize {animation:none}
        }
        </style>
        <div class="larkhall-brand">Larkhall Coffee Roasters</div>
        """, unsafe_allow_html=True)
