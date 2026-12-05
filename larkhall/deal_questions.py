import re
from pathlib import Path

import streamlit as st

from larkhall.calcs import day_label, money, pounds, supplier_spend
from larkhall.reviews import supporting_downloads
from larkhall.speech import SpeechError, configured_speech


TRIAL = "Single trial delivery"
REPEAT = "Repeat deliveries"
FREQUENCY_KEY = "decision_frequency"
QUESTION_STATE = "decision_question"
CHANGE_STATE = "decision_question_change"
EXPLAIN = "explain"
CORRECT = "correct"


def intent(transcript):
    normal = " ".join(re.findall(r"[a-z0-9]+", transcript.lower()))
    if re.fullmatch(r"(?:please )?(?:make it|change it to|switch to) (?:one|1|a) (?:single )?trial delivery(?: please)?", normal):
        return CORRECT
    if (normal.startswith("why") and "upfront" in normal and "first delivery" in normal
            and any(word in normal.split() for word in ("cost", "spend", "spending"))):
        return EXPLAIN
    return None


def cash_phrase(amount):
    return pounds(amount).removesuffix(".00")


def answer_upfront(before, rows, first_receipt, omitted, deposit_pct=0):
    upfront = supplier_spend(before)
    first = [row for row in rows if row["delivery"] == 1 and row["amount"] is not None]
    first_total = sum(money(row["amount"]) for row in first)
    first_before = [(index, event) for index, event in before if index == 1]
    first_paid = supplier_spend(first_before)
    other = [(index, event) for index, event in before if index != 1]
    grouped = {}
    for index, event in other:
        group = grouped.setdefault(index, [])
        group.append((index, event))
    lines = [
        f"The first delivery has {cash_phrase(first_total)} in known costs. "
        f"Upfront spend is {cash_phrase(upfront)} in the model, before the first Steamline "
        f"{'invoice balance' if deposit_pct else 'receipt'} on "
        f"{day_label(first_receipt)}.",
        f"{cash_phrase(first_paid)} of the first delivery is scheduled before that receipt.",
    ]
    for index, payments in list(grouped.items())[:3]:
        days = sorted({event.date for _, event in payments})
        when = day_label(days[0]) if len(days) == 1 else f"{day_label(days[0])} to {day_label(days[-1])}"
        batch = f"Delivery {index}" if index is not None else "One-off costs"
        lines.append(f"{batch} adds {cash_phrase(supplier_spend(payments))} on {when}.")
    if len(grouped) > 3:
        remaining = [payment for payments in list(grouped.values())[3:] for payment in payments]
        lines.append(f"Other payments in the timeline add {cash_phrase(supplier_spend(remaining))}.")
    statuses = list(dict.fromkeys(event.source for _, event in before))
    if statuses:
        lines.append("Timing evidence: " + "; ".join(statuses) + ".")
    if deposit_pct:
        lines.append("The proposed deposit helps fund the deal but does not reduce these supplier costs.")
    if omitted:
        missing = list(dict.fromkeys(re.sub(r"^(?:Delivery \d+|One-off): ", "", item.split(" — ", 1)[0])
                                     for item in omitted))
        lines.append("The records cannot establish the full difference. Check " + "; ".join(missing) + ".")
    return " ".join(lines)


def transcribe_audio(client, upload):
    return client.transcribe(upload.getvalue(), Path(upload.name).suffix.lower().lstrip("."))


def set_reply(state, spoken, client):
    state["answer"] = spoken
    state.pop("audio", None)
    state.pop("error", None)
    if client:
        try:
            state["audio"] = client.speak(spoken)
        except SpeechError as error:
            state["error"] = str(error)


def submit_question(state, transcript, client, before, rows, first_receipt, omitted, deposit_pct):
    state.update(transcript=transcript, intent=intent(transcript))
    for key in ("audio", "answer", "error", "editing"):
        state.pop(key, None)
    if state["intent"] == EXPLAIN:
        set_reply(state, answer_upfront(before, rows, first_receipt, omitted, deposit_pct), client)
    elif state["intent"] is None:
        state["error"] = ("This demo can explain why upfront spend differs from the first delivery’s cost, "
                          "or understand “Make it one trial delivery.”")


def retry_question():
    generation = st.session_state[QUESTION_STATE]["generation"]
    st.session_state[QUESTION_STATE] = {"generation": generation + 1}


def apply_trial(upfront):
    st.session_state[FREQUENCY_KEY] = TRIAL
    st.session_state[CHANGE_STATE] = upfront


def show_deal_questions(*, choice, delivery_count, before, rows, first_receipt, omitted, deposit_pct,
                        review_required, context):
    st.header("Ask about this deal")
    st.caption("Ask why upfront spend is higher than the cost of the first delivery, "
               "or say “Make it one trial delivery.”")
    client = configured_speech()
    state = st.session_state.setdefault(QUESTION_STATE, {"generation": 0})
    if state.get("context") != context:
        generation = state["generation"]
        state.clear()
        state.update(generation=generation + 1, context=context)
    generation = state["generation"]
    answer_inputs = client, before, rows, first_receipt, omitted, deposit_pct
    if CHANGE_STATE in st.session_state:
        before_change = st.session_state.pop(CHANGE_STATE)
        after_change = supplier_spend(before)
        difference = after_change - before_change
        change = ("unchanged" if not difference else
                  f"{cash_phrase(abs(difference))} {'less' if difference < 0 else 'more'} than before")
        set_reply(state, f"Applied Maya’s proposed alternative: one trial delivery. "
                         f"Modelled upfront spend is now {cash_phrase(after_change)}, {change}. "
                         "The original Steamline enquiry is unchanged.", client)
    if client:
        st.caption("ElevenLabs receives recordings for transcription and the written answer for playback. "
                   "Keep your recording to this deal.")
        recording = st.audio_input("Record a short question", key=f"deal_recording_{generation}")
        upload = st.file_uploader("Or upload a voice note", type=["wav", "mp3", "m4a", "ogg", "webm"],
                                  key=f"deal_upload_{generation}")
        audio = upload or recording
        if st.button("Transcribe recording", disabled=audio is None, key=f"transcribe_{generation}"):
            for key in ("transcript", "intent", "editing", "answer", "audio", "error"):
                state.pop(key, None)
            try:
                submit_question(state, transcribe_audio(client, audio), *answer_inputs)
            except SpeechError as error:
                state.pop("answer", None)
                state.pop("audio", None)
                state["error"] = str(error)
    else:
        st.info("Voice is unavailable on this server. Type your question for an on-screen answer.")
    typed = st.text_input("Type a question or correction", key=f"deal_typed_{generation}")
    if st.button("Ask", disabled=not typed.strip(), key=f"deal_ask_{generation}"):
        submit_question(state, typed.strip(), *answer_inputs)
    if state.get("transcript"):
        st.markdown("**Transcript**")
        st.text(state["transcript"])
    if state.get("intent") == CORRECT:
        current = 1 if choice == TRIAL else delivery_count
        st.write(f"Current number of deliveries: **{current}** · Proposed: **1 trial delivery**")
        trial_upfront = supplier_spend([(index, event) for index, event in before if index in (1, None)])
        st.caption(f"Estimated upfront supplier spend: {pounds(supplier_spend(before))} → {pounds(trial_upfront)}.")
        st.caption("This is Maya’s proposed alternative, not a change to Steamline’s enquiry.")
        apply_col, edit_col = st.columns(2)
        apply_col.button("Apply change", disabled=current == 1, on_click=apply_trial,
                         args=(supplier_spend(before),), key=f"deal_apply_{generation}")
        if edit_col.button("Edit", key=f"deal_edit_{generation}"):
            state["editing"] = True
    if state.get("editing"):
        edited = st.text_input("Edit the transcript", value=state["transcript"], key=f"deal_edit_text_{generation}")
        if st.button("Use edited transcript", disabled=not edited.strip()):
            submit_question(state, edited.strip(), *answer_inputs)
            st.rerun()
    if state.get("error"):
        st.warning(state["error"])
    if state.get("answer"):
        st.write(state["answer"])
        if state.get("audio"):
            st.audio(state["audio"], format="audio/mpeg", autoplay=True)
        st.markdown("[See dated payments and sources](#what-you-pay-upfront), or open **Cash timeline and comparison details**.")
        with st.expander("Supporting records"):
            supporting_downloads([event.source for _, event in before], prefix="voice_evidence")
            if all("Illustrative test case" in event.source for _, event in before):
                st.caption("Illustrative test case, not a supplier invoice.")
        if review_required:
            st.caption("These are forecast figures, not a recommendation. Open Fiona’s review below.")
    st.button("Try again", on_click=retry_question, key="deal_retry")
