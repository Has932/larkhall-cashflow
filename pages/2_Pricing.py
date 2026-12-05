from decimal import Decimal, ROUND_CEILING
from math import ceil
from pathlib import Path
from typing import NamedTuple

import streamlit as st


RECORDS = Path(__file__).resolve().parents[1] / "clients" / "larkhall"


class DeliveryPrice(NamedTuple):
    green_kg: Decimal
    beans: Decimal
    bags: int
    cartons: int
    packaging: Decimal
    revenue: Decimal
    cost: Decimal
    left: Decimal
    margin: Decimal | None
    break_even: Decimal


def price_delivery(roasted_kg, price, yield_pct, green_rate, bag_rate, carton_rate,
                   carton_capacity, delivery_charge):
    roasted, price, yield_pct, green_rate, bag_rate, carton_rate, carton_capacity, delivery = (
        Decimal(str(value)) for value in (
            roasted_kg, price, yield_pct, green_rate, bag_rate, carton_rate,
            carton_capacity, delivery_charge,
        )
    )
    green_kg = roasted * 100 / yield_pct
    beans = green_kg * green_rate
    bags, cartons = ceil(roasted), ceil(roasted / carton_capacity)
    packaging = bags * bag_rate + cartons * carton_rate
    revenue = roasted * price
    cost = beans + packaging + delivery
    left = revenue - cost
    margin = left / revenue * 100 if revenue else None
    break_even = (cost / roasted).quantize(Decimal("0.01"), rounding=ROUND_CEILING)
    return DeliveryPrice(green_kg, beans, bags, cartons, packaging, revenue, cost, left, margin, break_even)


def evidence(path, line):
    file = RECORDS / path
    st.caption(f"{file.name} — {line}")
    if file.is_file():
        st.download_button(
            f"Download {file.name}", file.read_bytes(), mime="application/pdf", key=path,
        )


def main():
    st.set_page_config(page_title="Price the order", page_icon="☕", layout="wide")
    st.title("Price the order")
    st.write("Estimate the cost and lowest selling price for one Steamline delivery.")
    st.caption("All prices, costs and results are in GBP excluding VAT. The wholesale roasted coffee line is zero-rated.")
    example = st.radio("Input set", ["Larkhall records", "Illustrative test case"], horizontal=True)
    test = example == "Illustrative test case"
    if test:
        st.info("Illustrative test only: 20 kg roasted at £15/kg, 80% yield, £6/kg green beans, £10 packaging and £20 delivery.")
    else:
        st.info("Steamline has not agreed a price or a quantity per delivery. The starting values are editable comparisons, not a quote.")

    st.header("One delivery")
    order, materials, freight = st.columns(3)
    with order:
        quantity = st.number_input("Roasted coffee ordered (kg)", min_value=0.01,
                                   value=20.0 if test else 28.0, key=f"quantity_{test}")
        price = st.number_input("Proposed selling price (£/kg roasted)", min_value=0.0,
                                value=15.0 if test else 19.50, key=f"price_{test}")
        if not test:
            evidence("sales-invoices/LCR-1265.pdf",
                     "Tulse Hill Roost, 21 Nov 2026: Arch Rival Espresso Blend (1 kg), 28 kg at £19.50/kg (0% VAT). Historical comparison.")
        roast_yield = st.number_input("Roast yield (%)", min_value=0.1, max_value=100.0,
                                     value=80.0, key=f"roast_yield_{test}")
        st.caption("Assumption until confirmed: roasted kg as a share of green kg.")
    with materials:
        bean_rate = st.number_input("Green beans (£/kg green)", min_value=0.0,
                                    value=6.0 if test else 8.0, key=f"bean_rate_{test}")
        if not test:
            evidence("bills/bluebell_coffee_imports_BCI-5478.pdf",
                     "Colombia Huila Washed Excelso: 760 kg at £8.00/kg (0% VAT). Proxy, not a confirmed Arch Rival blend cost.")
            evidence("price-lists/Bluebell_Price_List_2026_H2.pdf",
                     "BB-COL-WSH: £8.00/kg through Dec 2026. No January rate confirmed.")
        bag_rate = st.number_input("Packaging (£ per 1 kg bag)", min_value=0.0, format="%.3f",
                                   step=0.001, value=0.50 if test else 0.214, key=f"bag_rate_{test}")
        if not test:
            evidence("bills/pressmark_packaging_PM-2026-1018.pdf",
                     "1 kg Matte Kraft Valve Coffee Bags: £214 ex VAT per 1,000 (£0.214 each).")
            evidence("price-lists/Pressmark_Price_List_2026_H2.pdf",
                     "PM-1KG-VLV: £182 ex VAT per 1,000; model uses the higher observed invoice rate.")
    with freight:
        carton_rate = st.number_input("Packaging (£ per carton)", min_value=0.0,
                                      value=0.0 if test else 0.84, key=f"carton_rate_{test}")
        carton_capacity = st.number_input("Capacity (roasted kg per carton)", min_value=0.01,
                                          value=10.0, key=f"carton_capacity_{test}")
        st.caption("Packing assumption: 1 kg bags and this editable carton capacity.")
        if not test:
            evidence("bills/pressmark_packaging_PM-2026-1120.pdf",
                     "Corrugated Wholesale Shipping Cartons: £84 ex VAT per 100 (£0.84 each).")
        courier = st.number_input("Fixed delivery charge (£ per delivery)", min_value=0.0,
                                  value=20.0 if test else None, key=f"courier_{test}")
        if not test:
            evidence("bills/dashline_couriers_DL-UK-202611.pdf",
                     "UK Wholesale & Online Subscription Parcels, November: £340 ex VAT for one month. No per-delivery rate; enter a Vauxhall quote or estimate.")

    delivery = courier if courier is not None else 0.0
    result = price_delivery(quantity, price, roast_yield, bean_rate, bag_rate, carton_rate,
                            carton_capacity, delivery)

    st.header("Delivery economics")
    if courier is None:
        st.warning("Delivery charge is unknown and excluded. The cost and break-even below are lower bounds for the modelled costs, not a price recommendation.")
    st.caption("Includes green beans, bags, cartons and the entered courier charge. Excludes labour, roast energy, labels and other overheads; add these before treating break-even as a fully loaded price.")
    margin = f"{result.margin:,.1f}%" if result.margin is not None else "—"
    metrics = st.columns(5)
    metrics[0].metric("Revenue", f"£{result.revenue:,.2f}")
    metrics[1].metric("Total included cost", f"£{result.cost:,.2f}")
    metrics[2].metric("Left after included costs", f"£{result.left:,.2f}")
    metrics[3].metric("Margin on included costs", margin)
    metrics[4].metric("Break-even per roasted kg", f"£{result.break_even:,.2f}")

    with st.expander("See the calculations"):
        courier_line = f"£{delivery:,.2f} fixed" if courier is not None else "unknown, excluded"
        st.markdown(
            f"- **Revenue:** {quantity:g} roasted kg × £{price:,.2f}/kg = £{result.revenue:,.2f}.\n"
            f"- **Green coffee:** {quantity:g} kg ÷ {roast_yield:g}% = {result.green_kg:,.2f} green kg; "
            f"× £{bean_rate:,.2f}/kg = £{result.beans:,.2f}.\n"
            f"- **Packaging:** {result.bags} bags × £{bag_rate:,.3f} + "
            f"{result.cartons} cartons × £{carton_rate:,.2f} = £{result.packaging:,.2f}; "
            "bag and carton counts rounded up to whole units.\n"
            f"- **Courier:** {courier_line}.\n"
            f"- **Total included cost:** beans + packaging + included courier = £{result.cost:,.2f}.\n"
            f"- **Left after costs:** £{result.revenue:,.2f} − £{result.cost:,.2f} = £{result.left:,.2f}.\n"
            f"- **Margin:** amount left ÷ revenue × 100 = {margin}; undefined at zero revenue.\n"
            f"- **Break-even:** unrounded included costs ÷ {quantity:g} roasted kg, rounded up to "
            f"the next penny when needed = £{result.break_even:,.2f}/kg."
        )


if __name__ == "__main__":
    main()
