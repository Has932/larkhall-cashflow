# larkhall-cashflow

Teammate	Workflow	Inputs	What Maya gets
1	Understand the offer — “What exactly is Steamline asking me to commit to?”	Forwarded enquiry in this-week/, plus Larkhall’s wholesale invoices for comparison	An order summary showing quantity, delivery frequency, price and payment terms. Each term links to its source. Missing details become questions Maya can send to Priya.
2	Price the order — “Will I make enough money on each delivery?”	Supplier bills, price lists and editable order inputs	A calculator showing estimated cost per delivery, selling price, margin and break-even price per kilo. Maya can change the bean price or quantity and see whether the order is still worthwhile.
3	Forecast the cash gap — “Can I pay my bills while Steamline takes 60 days to pay?”	Bank CSVs, expected regular payments and manually entered order costs and dates	A dated cash forecast with and without the order. It shows the lowest projected balance, the date it occurs and the payments that cause it.
4	Negotiate payment terms — “What should I ask Steamline for before I agree?”	Manually entered order value, upfront costs, cash Maya is willing to commit and payment terms	A comparison of no deposit, a deposit and a smaller trial shipment. Maya selects an option and gets a draft counteroffer with specific amounts and dates.


The split between 3 and 4 matters. Workflow 3 looks at the whole business over time, including wages, suppliers and other expected receipts. Workflow 4 looks at one proposed order and calculates terms Maya could offer. For example, if a delivery costs £6,000 upfront, Maya is willing to fund £2,000 herself and the selling price is £10,000, workflow 4 can propose a £4,000 deposit (40%). It can do that without a bank forecast. Those figures are illustrative.

How to code it independently: Give each person one Streamlit page with its own inputs, calculation and result. Use four files in pages/: 1_Offer.py, 2_Pricing.py, 3_Cash_Forecast.py and 4_Counteroffer.py. Agree on units at the start: kilograms per delivery, pounds per delivery and calendar days for payment terms. Each page should run with its own inputs even if the other three pages are empty.

For the two-minute demo, lead with workflow 3 and finish with workflow 4. Show the week Maya’s cash is tightest, then show the counteroffer she can make. Use workflows 1 and 2 to answer the judge’s natural question: “Where did those terms and costs come from?”


## Running the app

```bash
pip install -r requirements.txt
streamlit run app.py              # all pages
streamlit run pages/1_Offer.py    # Workflow 1 on its own
```

### Workflow 1: Understand the offer (`pages/1_Offer.py`)

- Finds the forwarded Steamline email in `this-week/` and separates Maya's forwarding note from Priya's original wording.
- Offer summary: quantity, delivery frequency, price and payment terms, each with a **View source** popover. Missing terms show **Needs confirmation**; estimates are labelled.
- Compares the order with wholesale invoices in `data/larkhall/` (PDFs plus `wholesale_invoices.csv` and `cafes.csv`, regenerated with `python scripts/extract_offer_data.py <path-to-data-pack>`, which needs `pypdf` and `openpyxl`).
- Drafts an editable, copyable reply to Priya from the unresolved questions only.
- Tests: `pip install pytest && python -m pytest tests`.
