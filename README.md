# Larkhall Coffee Roasters · Deal or no deal?

Can Maya at Larkhall Coffee Roasters afford Steamline’s wholesale order, and on what terms? This Streamlit app shows how much she needs to spend before getting paid, when cash falls below her buffer, and whether a trial or a deposit could help.

| Page | What Maya can do |
| --- | --- |
| **Offer** | Read Priya’s enquiry, check the evidence, and test a reported change to payment terms. |
| **Price** | Estimate the cost, margin and break-even price of a delivery; check when suppliers need paying. |
| **Cash** | Compare original and revised payment terms against wages, supplier bills and the cash buffer. |
| **Reply** | Compare accepting the terms, asking for a deposit, or proposing a smaller trial, then draft a reply. |
| **Decide** | See the cash impact together, inspect the payments behind a dip, and ask or propose a change by voice. |

**Sourced vs. mocked:** The Streamline enquiry, wholesale invoices, bank CSV and supplier bills are unchanged source records from the synthetic Larkhall data pack. The 90-day WhatsApp sample and £12,000 cash example are illustrative, not agreed terms or actual transactions. Fiona’s review is stored locally, with no login or notifications. ElevenLabs transcription and speech playback are live when server credentials are configured; typed input works without them.

## Team

- Muhamed Hasan Chaudhry
- Md Mainul Islam Satabddo
- Samyak Raja
- Gauri Sharma

## Run the full app

From the repository root, run:

```sh
python -m pip install streamlit pandas requests
python -m streamlit run app.py --server.port 8501
```

Open [the deal dashboard](http://localhost:8501/decision) or [start at Offer](http://localhost:8501).
Use the sidebar to switch pages without leaving the Streamlit session.
In **Offer**, paste a WhatsApp transcript or load the labelled sample, then choose
**Apply to scenario**. Price, Cash and Reply can use that timing. Applying a scenario
does not mark it as agreed or change pricing inputs.
Offer also shares the delivery cadence, open questions and any explicitly labelled demo schedule.
In **Price**, review **Supplier payments and dates** before opening **Cash**. Cash uses dated
supplier payments when available, flags missing amounts or dates, and can switch back to manual inputs.

## Two-minute demo script

Have a teammate narrate. Use captions if helpful, but leave a pause for the app’s own ElevenLabs spoken reply.

| Time | On screen | Narration |
| --- | --- | --- |
| 0:00–0:15 | Open **Decide**. | “This is for Maya, who runs Larkhall Coffee Roasters. Steamline wants a much bigger wholesale order. It might turn a profit, but can Maya pay her bills before Steamline pays her? We built this to answer that before she commits.” |
| 0:15–0:37 | Open **Offer** and the payment-terms source, then **Price** and its supplier sources. Briefly show **Cash** and **Reply**; if Fiona’s gate is present, point it out. | “Priya’s email says 60 days from invoice. Price traces costs back to the supplier records; Cash compares the bank balance over time. Reply turns a fundable option into a draft, but if repeat deliveries push cash below the buffer, Fiona reviews it first.” |
| 0:37–0:55 | Back in **Decide**, open **Settings and assumptions**, select the **Illustrative £12,000 repeat-delivery example**, then close Settings. Click the lowest point. | “Here’s our labelled example. Two batches cost £8,000 before Steamline pays. With payroll, the second batch takes cash to £1,000—£2,000 below Maya’s buffer. I can tap the dip to see exactly what caused it.” |
| 0:55–1:08 | Click **90 days**. Leave the original and revised labels visible. | “Watch the payment move from 6 March to 5 April. It’s still the same £8,000 payment. Cash is simply tied up for another 30 days.” |
| 1:08–1:30 | Open **Ask about this deal**. Say or upload “Make it one trial delivery,” transcribe, show the preview and select **Apply change**. Let the spoken result play. | “Maya can say what she wants to change. Nothing happens until she confirms. Now listen to the result.” |
| 1:30–2:00 | Show **£4,000 upfront** and **£5,000 lowest projected cash**. Keep the **£8,000 → £4,000** spend comparison visible. | “The trial halves upfront spend to £4,000 and keeps the forecast above the buffer, without rewriting the enquiry. Our forecasts and voice interaction work; the example and WhatsApp message are illustrative, and Fiona review is local. For our first users, I’d connect live supplier bills so payment dates don’t have to be entered or estimated.” |

## Workflow 1: Understand the offer

To run this page by itself:

```sh
streamlit run pages/1_Offer.py
```

The page is independent of the other workflows. It includes the original forwarded email in
`this-week/larkhall/email/` and the two Pilgrim Coffee House invoices used for the comparison in
`clients/larkhall/sales-invoices/`.

## Workflow 2: Price the order

```sh
streamlit run pages/2_Pricing.py
```

Enter one delivery’s quantity and proposed selling price. The calculator uses ex-VAT costs
and shows gaps where a Steamline-specific cost is unknown. Select **Illustrative test case**
for the separately labelled 20 kg example. When running separately, enter the revised
payment term manually; standalone servers do not share session state.
Cash timing is separate from ex-VAT economics: the cash plan includes applicable VAT and separates
recurring supplier payments from one-off setup. Bluebell and Pressmark dates are projections based
on historical invoice terms, not confirmed Steamline supplier commitments. Edit them from actual bills
when available. Bulk purchases and courier terms may differ from the assumptions.

## Workflow 3: Forecast the cash gap

```sh
streamlit run pages/3_Cash_Forecast.py
```

The forecast opens with the last daily bank close, selected baseline cash movements, and
two illustrative Steamline deliveries. Edit or delete those rows and add any missing receipts,
payments or deliveries. Cash amounts include any payable VAT. The chart compares the original and
revised cash timelines with business as usual, through the final revised receipt or a later forecast
end date. Select a receipt to see both dates. The revised term can also be entered manually.

## Workflow 4: Negotiate payment terms

```sh
streamlit run pages/4_Counteroffer.py
```

Set the cash you can commit and compare accepting the selected terms, a deposit and a smaller trial
before drafting a message. The default deal is the labelled £2,000 cash-limit example;
enter the payment term manually if you have not applied a scenario from Offer. Run Forecast in the
same session to see the repeat-delivery cash exposure at matching terms; the minimum deposit on
this page only covers the first delivery.

When a repeat batch pushes the projected daily close below the buffer before the first customer
receipt, or deepens an existing shortfall, Forecast flags the date and payments for Fiona. Use
the labelled repeat-delivery test case to compare adding and removing the second batch.
In Counteroffer, **Open Fiona’s review screen** to record a clarification request or approve a
specific recommendation. Pending cases do not generate drafts. Review URLs restore the exact
scenario after a browser refresh; approvals do not apply to materially changed inputs.
Decisions are stored locally in `~/.larkhall-cashflow/reviews/` (or `LARKHALL_REVIEW_DIR`).
This is a demo reviewer mode, not an authenticated or notification workflow.

## Deal or no deal?

Use the sidebar’s **Decide** page, or run `streamlit run pages/5_Decision.py`
independently. The decision page compares one delivery with repeat deliveries using
the same cash assumptions. It shows upfront supplier spending, the first estimated
receipt, both cash lows and the deciding figures. It uses Offer and Pricing input
when available, otherwise it uses sourced starting estimates. Open **Settings and assumptions**
and select the labelled £12,000 example to demonstrate the £2,000 shortfall and Fiona’s review.

**Ask about this deal** accepts either a short recording or an uploaded voice note
and displays the transcript. Set `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID` in the
server environment (do not commit the values), then launch with `streamlit run app.py`.
Recording and speech playback use ElevenLabs; without the settings the same flow
works with typed input and on-screen answers. Try “Why is my upfront spend higher
than the cost of the first delivery?” or “Make it one trial delivery.” A correction
only changes the scenario after **Apply change**.

The email and records are unchanged excerpts from the [Keane & Keith synthetic data, Alfrd](https://github.com/1337Xcode/alfrd-keane-keith-pack/releases),
licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Run the page tests with `python -m unittest discover -s tests`.
