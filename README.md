# larkhall-cashflow

Teammate	Workflow	Inputs	What Maya gets
1	Understand the offer — “What exactly is Steamline asking me to commit to?”	Forwarded enquiry in this-week/, plus Larkhall’s wholesale invoices for comparison	An order summary showing quantity, delivery frequency, price and payment terms. Each term links to its source. Missing details become questions Maya can send to Priya.
2	Price the order — “Will I make enough money on each delivery?”	Supplier bills, price lists and editable order inputs	A calculator showing estimated cost per delivery, selling price, margin and break-even price per kilo. Maya can change the bean price or quantity and see whether the order is still worthwhile.
3	Forecast the cash gap — “Can I pay my bills while Steamline takes 60 days to pay?”	Bank CSVs, expected regular payments and manually entered order costs and dates	A dated cash forecast with and without the order. It shows the lowest projected balance, the date it occurs and the payments that cause it.
4	Negotiate payment terms — “What should I ask Steamline for before I agree?”	Manually entered order value, upfront costs, cash Maya is willing to commit and payment terms	A comparison of no deposit, a deposit and a smaller trial shipment. Maya selects an option and gets a draft counteroffer with specific amounts and dates.


The split between 3 and 4 matters. Workflow 3 looks at the whole business over time, including wages, suppliers and other expected receipts. Workflow 4 looks at one proposed order and calculates terms Maya could offer. For example, if a delivery costs £6,000 upfront, Maya is willing to fund £2,000 herself and the selling price is £10,000, workflow 4 can propose a £4,000 deposit (40%). It can do that without a bank forecast. Those figures are illustrative.

How to code it independently: Give each person one Streamlit page with its own inputs, calculation and result. Use four files in pages/: 1_Offer.py, 2_Pricing.py, 3_Cash_Forecast.py and 4_Counteroffer.py. Agree on units at the start: kilograms per delivery, pounds per delivery and calendar days for payment terms. Each page should run with its own inputs even if the other three pages are empty.

For the two-minute demo, lead with workflow 3 and finish with workflow 4. Show the week Maya’s cash is tightest, then show the counteroffer she can make. Use workflows 1 and 2 to answer the judge’s natural question: “Where did those terms and costs come from?”

## Run the full app

From the repository root, run:

```sh
python -m pip install streamlit
streamlit run app.py
```

Open `http://localhost:8501` and use the sidebar to switch pages without leaving the Streamlit session.
In **Understand the offer**, paste a WhatsApp transcript or load the labelled sample, then choose
**Apply to scenario**. Pricing, Forecast and Counteroffer can use that timing. Applying a scenario
does not mark it as agreed or change pricing inputs.
Offer also shares the delivery cadence, open questions and any explicitly labelled demo schedule.
In Pricing, review **Cash payments by delivery** before opening Forecast. Forecast uses dated
Pricing payments when available, flags missing amounts or dates, and can switch back to manual inputs.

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

Use the sidebar’s **Deal or no deal?** page, or run `streamlit run pages/5_Decision.py`
independently. The decision page compares one delivery with repeat deliveries using
the same cash assumptions. It shows upfront supplier spending, the first estimated
receipt, both cash lows and the deciding figures. It uses Offer and Pricing input
when available, otherwise it uses sourced starting estimates. Select the labelled
£12,000 example to demonstrate the £2,000 shortfall and Fiona’s review.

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
