import json
import os
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile

import streamlit as st

from larkhall.calcs import pounds as money


ROOT = Path(__file__).resolve().parents[1]


def review_file(review_id):
    if not re.fullmatch(r"[a-f0-9]{64}", review_id or ""):
        raise ValueError("Invalid Fiona review reference.")
    root = Path(os.environ.get("LARKHALL_REVIEW_DIR", Path.home() / ".larkhall-cashflow" / "reviews"))
    return root / f"{review_id}.json"


def load_review(review_id):
    try:
        return json.loads(review_file(review_id).read_text())
    except FileNotFoundError:
        return None


def save_review(review_id, record):
    path = review_file(review_id)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        json.dump(record, tmp, default=str)
    Path(tmp.name).replace(path)


def serialisable_forecast(forecast):
    return json.loads(json.dumps(forecast, default=str))


def supporting_downloads(sources, *, prefix="review"):
    text = " ".join(sources)
    for path in sorted((ROOT / "clients/larkhall").rglob("*")):
        if path.suffix in (".csv", ".pdf") and path.name in text and path.is_file():
            st.download_button(f"Download {path.name}", path.read_bytes(), file_name=path.name, key=f"{prefix}_{path.name}")


def fiona_review(review_id, record, options, evidence_matches):
    forecast, inputs = record["forecast"], record["inputs"]
    terms = str(inputs["days"])
    alert = forecast["review"].get(terms)
    st.header("Needs Fiona’s review")
    if not alert:
        st.warning("The selected terms have not been forecast. Re-run Forecast at these terms before Fiona can approve.")
    else:
        st.write(f"On {date.fromisoformat(alert['date']):%d %B %Y}, the model projects "
                 f"**{money(Decimal(alert['balance']))}** with repeat deliveries, versus "
                 f"**{money(Decimal(alert['first_balance']))}** with one delivery. Against the "
                 f"**{money(Decimal(forecast['buffer']))}** buffer, the repeat shortfall is "
                 f"**{money(Decimal(alert['shortfall']))}**; repeat costs worsen it by "
                 f"**{money(Decimal(alert['worsening']))}**.")
        st.caption(f"First receipt projected on {date.fromisoformat(alert['first_receipt']):%d %B %Y}. "
                   f"Opening cash evidence: {forecast['opening_source']}.")
        st.dataframe([{"Date": day, "Payment": name, "GBP": money(Decimal(amount)), "Source / status": source}
                      for day, name, amount, source in alert["payments"]], hide_index=True)
        supporting_downloads([forecast["opening_source"], *(row[3] for row in alert["payments"])])
    st.markdown("**Assumptions and facts to verify**")
    for assumption in forecast["assumptions"]:
        st.write(f"• {assumption}")
    if record["status"] == "approved" and evidence_matches:
        st.success(f"Fiona approved: {record['option']}.")
        st.write(record["note"])
        return record["option"]
    if record["status"] == "clarification":
        st.info(f"Pending Fiona’s review. Clarification requested: {record['note']}")
    else:
        st.info("Pending Fiona’s review. This scenario has no recommendation or draft yet.")
    if not st.checkbox("Open Fiona’s review screen", key=f"reviewer_{review_id}"):
        return None
    st.caption("Demo reviewer mode on this installation; it does not authenticate Fiona or send notifications.")
    with st.form(f"fiona_review_{review_id}"):
        note = st.text_area("Fiona’s decision or question", value=record.get("note", ""))
        option = st.selectbox("Recommendation to approve", options) if options and evidence_matches else None
        request = st.form_submit_button("Request clarification")
        approve = st.form_submit_button("Record decision and approve recommendation", disabled=option is None)
        if request or approve:
            if not note.strip():
                st.error("Enter a question or the reason for your decision.")
            else:
                record.update(status="approved" if approve else "clarification",
                              note=note.strip(), option=option if approve else None)
                save_review(review_id, record)
                st.rerun()
    return None
