from collections import defaultdict
from datetime import timedelta
from itertools import groupby

import altair as alt
import pandas as pd
import streamlit as st

from larkhall.calcs import day_label, pounds, supplier_spend


CAT_ORDER = ("Beans", "Packaging", "Delivery", "Other costs")


def upfront_categories(payments):
    groups = defaultdict(list)
    for index, event in payments:
        name = event.description.partition(": ")[2]
        category = ("Beans" if name == "Green beans" else
                    "Packaging" if name in ("1 kg bags", "Shipping cartons") else
                    "Delivery" if name.startswith("Courier") else "Other costs")
        groups[category].append((index, event))
    return dict(groups)


def category_spend(payments):
    groups = upfront_categories(payments)
    return {category: supplier_spend(groups.get(category, ())) for category in CAT_ORDER}


def payment_timeline(original, proposed, start, end, motion_from):
    def position(day):
        return max(3, min(97, 3 + 94 * (day - start).days / max(1, (end - start).days)))

    moving = " larkhall-slide" if motion_from else ""
    original_x, current_x = position(original.date), position(proposed.date)
    st.html(
        f'<div class="larkhall-receipt-comparison" aria-label="Estimated first invoice balance">'
        f'<div class="larkhall-receipt-track" aria-hidden="true">'
        f'<span class="larkhall-receipt-ghost" style="left:{original_x}%"></span>'
        f'<span class="larkhall-receipt-dot{moving}" style="--from:{position(motion_from or proposed.date)}%;'
        f'--to:{current_x}%"></span></div>'
        f'<div class="larkhall-receipt-labels"><span>Original payment <strong>{day_label(original.date)}'
        f'</strong> · {pounds(original.amount)}</span><span>Scenario payment <strong>{day_label(proposed.date)}'
        f'</strong> · {pounds(proposed.amount)}</span></div></div>'
    )


def dip_payments(path, low):
    payments = []
    for day in path:
        if day.closing > day.opening:
            payments.clear()
        payments.extend(event for event in day.events if event.amount < 0)
        if day == low:
            break
    return payments


def cash_chart(original, proposed, scale_paths, buffer, markers):
    end = max(path[-1].date for path in scale_paths)
    values = [float(buffer), *(float(day.closing) for path in scale_paths for day in path)]
    padding = max((max(values) - min(values)) * .08, 100)
    x = alt.X("Date:T", title=None, scale=alt.Scale(type="utc", domain=[original[0].date.isoformat(), end.isoformat()]),
              axis=alt.Axis(format="%d %b", tickCount=5, labelOverlap=True))
    y = alt.Y("Cash:Q", title="Cash (£)", scale=alt.Scale(domain=[min(values) - padding, max(values) + padding]),
              axis=alt.Axis(format="~s"))
    labels = ["Original offer", "Your scenario"]
    series = pd.DataFrame([{"Date": day.date.isoformat(), "Cash": float(day.closing), "Scenario": label}
                           for label, path in zip(labels, (original, proposed)) for day in path])
    line = alt.Chart(series).mark_line(interpolate="step-after", strokeWidth=2.5).encode(
        x=x, y=y, color=alt.Color("Scenario:N", title=None,
                                  scale=alt.Scale(domain=labels, range=["#877061", "#235e4c"]),
                                  legend=alt.Legend(orient="bottom")),
        strokeDash=alt.StrokeDash("Scenario:N", scale=alt.Scale(domain=labels, range=[[5, 4], [1, 0]]), legend=None),
    )
    rule = alt.Chart(alt.Data(values=[{"Cash": float(buffer)}])).mark_rule(
        color="#a2612b", strokeDash=[3, 3], strokeWidth=2,
    ).encode(y=y)
    floor_label = alt.Chart(alt.Data(values=[{"Date": original[0].date.isoformat(), "Cash": float(buffer)}])).mark_text(
        align="left", baseline="bottom", dx=5, dy=-4, color="#854c20",
    ).encode(x=x, y=y, text=alt.value(f"Cash buffer · {pounds(buffer)}"))
    closing = {day.date: day.closing for day in proposed}
    records = [{"Date": event.date.isoformat(), "Cash": float(closing[event.date]), "When": day_label(event.date),
                "Amount": pounds(event.amount), "Source": event.source, "Detail": event.description, "Kind": kind}
               for kind, event in markers]
    low = min(proposed, key=lambda day: day.closing)
    breach = next((day for day in proposed if day.closing < buffer), None)
    for kind, day in (("Lowest balance", low), ("First buffer breach", breach)):
        if day:
            records.append({"Date": day.date.isoformat(), "Cash": float(day.closing), "When": day_label(day.date),
                            "Amount": pounds(day.closing), "Source": "Forecast daily close", "Detail": kind, "Kind": kind})
    # Several movements may share a daily close. One marker exposes every entry on that date.
    days = defaultdict(list)
    for row in records:
        days[row["Date"]].append(row)
    points = []
    for day, entries in days.items():
        kinds = list(dict.fromkeys(row["Kind"] for row in entries))
        kind = next(name for name in ("First buffer breach", "Lowest balance", "First invoice balance",
                                     "Deposit", "Payroll", "Supplier payment") if name in kinds)
        points.append({**entries[0], "Selected": day, "Kind": kind,
                       "Detail": " | ".join(f"{row['Detail']}: {row['Amount']} ({row['Source']})" for row in entries)})
    pick = alt.selection_point(name="cash_day", fields=["Selected"], on="click", clear="dblclick")
    point_data = alt.Chart(alt.Data(values=points))
    dots = point_data.mark_point(filled=True, size=100, stroke="#fffaf2", strokeWidth=1.5).encode(
        x=x, y=y,
        shape=alt.Shape("Kind:N", title=None, scale=alt.Scale(
            domain=["Supplier payment", "Payroll", "First invoice balance", "Deposit", "Lowest balance", "First buffer breach"],
            range=["circle", "square", "diamond", "triangle-up", "triangle-down", "cross"],
        ), legend=None),
        color=alt.condition(alt.FieldOneOfPredicate(field="Kind", oneOf=["Lowest balance", "First buffer breach"]),
                            alt.value("#ad432f"), alt.value("#235e4c")),
        tooltip=[alt.Tooltip("When:N", title="Date"), alt.Tooltip("Detail:N", title="Amount and source")],
    ).add_params(pick)
    intervals = []
    for below, span in groupby(proposed, lambda day: day.closing < buffer):
        if below:
            dates = list(span)
            intervals.append({"Date": dates[0].date.isoformat(),
                              "Until": (dates[-1].date + timedelta(days=1)).isoformat()})
    shade = alt.Chart(alt.Data(values=intervals)).mark_rect(color="#ad432f", opacity=.12, clip=True).encode(
        x=x, x2="Until:T",
    )
    layers = [shade, line, rule, floor_label, dots]
    selected = st.altair_chart(alt.layer(*layers).properties(height=350), width="stretch",
                               key="decision_cash_chart", on_select="rerun", selection_mode="cash_day")
    if selected.selection.cash_day:
        day = selected.selection.cash_day[0]["Selected"]
        for row in days.get(day, ()):
            st.write(f"**{row['When']} · {row['Detail']}** · {row['Amount']} · {row['Source']}")
        if day == low.date.isoformat() and (payments := dip_payments(proposed, low)):
            st.markdown("**Payments behind the dip**")
            for event in payments:
                st.write(f"{day_label(event.date)} · {event.description} · {pounds(event.amount)} · {event.source}")
    st.caption(f"Your lowest close: {pounds(low.closing)} on {day_label(low.date)}. "
               + (f"First below buffer: {day_label(breach.date)}." if breach else "No daily close falls below the buffer."))


def upfront_chart(payments, previous, comparison_max):
    groups = upfront_categories(payments)
    st.header("What you pay upfront")
    st.caption("Dated supplier payments before the first scheduled invoice balance. Payroll and undated costs are excluded.")
    amounts = category_spend(payments)
    ceiling = max(1, comparison_max, *amounts.values(), *(previous or {}).values())
    rows = []
    for category, amount in amounts.items():
        old = previous[category] if previous else amount
        moving = " larkhall-resize" if old != amount else ""
        rows.append(f'<li><span>{category}</span><span class="larkhall-bar-track" aria-hidden="true">'
                    f'<span class="larkhall-bar-fill{moving}" style="--from:{100 * old / ceiling}%;'
                    f'--to:{100 * amount / ceiling}%"></span></span><strong data-spend="{amount}">{pounds(amount)}</strong></li>')
    st.html(f'<ul class="larkhall-spend-bars" aria-label="Upfront spend by category">{"".join(rows)}</ul>')
    if not groups:
        st.write("No dated supplier payments fall before the first invoice balance.")
        return
    category = st.selectbox("Inspect a cost category", [name for name in CAT_ORDER if name in groups])
    for _, event in groups[category]:
        st.write(f"**{day_label(event.date)} · {event.description} · {pounds(-event.amount)}** · {event.source}")
