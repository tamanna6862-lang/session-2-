import json
import numpy as np
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Who gets our retention budget?", layout="wide")
st.title("Who gets our retention budget?")
m = json.load(open("model.json"))
st.caption(f"Business First ML  |  RFM case  |  Segments built on {m['today']}, tested on the real next three months")

# ---- The campaign settings a user can change
st.sidebar.header("Campaign assumptions")
cost = st.sidebar.number_input("Contact cost per customer (£)", 0.0, 50.0, 3.0, step=0.5)
discount = st.sidebar.slider("Discount on the next order (%)", 0, 20, 5) / 100
win_back = st.sidebar.slider("Win-back: share of non-returners the campaign brings back (%)", 0, 50, 20) / 100
margin = st.sidebar.slider("Gross margin (%)", 10, 60, 30) / 100
budget = st.sidebar.number_input("Budget (£)", 0, 50_000, 2_000, step=500)

# ---- Economics of each segment: p and S were measured on the real next three months
rows = []
for name, s in m["segments"].items():
    extra = win_back * (1 - s["p"]) * s["S"] * (margin - discount)
    wasted = discount * s["p"] * s["S"]
    rows.append({"Segment": name, "Customers": s["customers"], "Came back anyway": s["p"],
                 "Avg spend if back (£)": s["S"], "Extra profit (£)": extra, "Wasted discount (£)": wasted,
                 "Net per customer (£)": extra - wasted - cost})
econ = pd.DataFrame(rows).set_index("Segment")

# ---- Spend the budget on the best segments first
money, plan = budget, {}
for seg, row in econ.sort_values("Net per customer (£)", ascending=False).iterrows():
    n = 0
    if row["Net per customer (£)"] > 0 and cost > 0:
        n = int(min(row["Customers"], money // cost))
    elif row["Net per customer (£)"] > 0:
        n = int(row["Customers"])
    money -= n * cost
    plan[seg] = n
econ["Contacted"] = pd.Series(plan)
econ["Expected net (£)"] = econ["Contacted"] * econ["Net per customer (£)"]

st.subheader("Business outcome")
b1, b2, b3 = st.columns(3)
b1.metric("Customers contacted", f"{int(econ['Contacted'].sum()):,} of {m['customers']:,}")
b2.metric("Budget used", f"£{budget - money:,.0f}")
b3.metric("Expected net value", f"£{econ['Expected net (£)'].sum():,.0f}")

show = econ.copy()
show["Came back anyway"] = (show["Came back anyway"] * 100).round(0).astype(int).astype(str) + "%"
st.dataframe(show.round(2))
st.bar_chart(econ["Net per customer (£)"])
st.write("Net per customer = extra profit from customers won back, minus the discount paid to customers who would have bought anyway, minus the contact cost. The win-back rate is an assumption: measure it with a control group.")

# ---- Score any customer with the saved RFM edges
st.subheader("Score a customer")
c1, c2, c3 = st.columns(3)
days = c1.number_input("Days since last order", 0, 1000, 60)
orders = c2.number_input("Number of orders", 1, 500, 3)
spend = c3.number_input("Total spend (£)", 0.0, 500_000.0, 800.0, step=100.0)
r = min(max(5 - int(np.searchsorted(m["r_edges"][1:-1], days, side="left")), 1), 5)
f = min(int(np.searchsorted(m["f_bands"], orders, side="left")) + 1, 5)
mm = min(max(int(np.searchsorted(m["m_edges"][1:-1], spend, side="left")) + 1, 1), 5)

def segment(r, f):
    if r >= 4 and f >= 4: return "Champions"
    if r >= 3 and f >= 3: return "Loyal customers"
    if r >= 4 and f == 1: return "New customers"
    if r >= 3 and f <= 2: return "Potential loyalists"
    if r <= 2 and f >= 3: return "At risk"
    return "Hibernating"

seg = segment(r, f)
st.success(f"Scores R{r} F{f} M{mm}: {seg}. Net value of contacting a customer in this segment: £{econ.loc[seg, 'Net per customer (£)']:,.2f}")
if orders == 1:
    st.warning("One order only: RFM has little to go on. Consider a welcome series instead of a discount.")
if spend > m["m_edges"][-2] * 10:
    st.warning("A very large account, probably a wholesaler. Hand it to an account manager rather than a mass campaign.")
