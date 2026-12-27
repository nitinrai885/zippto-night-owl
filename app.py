import duckdb, pandas as pd, streamlit as st

st.set_page_config(page_title="Zippto Night Owl", layout="wide")

@st.cache_data
def load():
    o = pd.read_parquet("data/orders_clean.parquet")
    s = pd.read_parquet("data/store_nights.parquet")
    for c in ["gmv", "discount", "delivery_fee", "refund_gmv", "net_revenue", "rider_cost", "packaging"]:
        o[c] = o[c].astype(float)
    s["store_cost"] = s.store_cost.astype(float)
    o["band"] = pd.cut(o.ts_ist.dt.hour, [-1, 3, 11, 17, 23],
                       labels=["Night 00-04", "Morning 04-12", "Afternoon 12-18", "Evening 18-24"]).astype(str)
    s["week"] = (pd.to_datetime(s.night) - pd.Timestamp("2026-08-03")).dt.days // 7 + 1
    o["night"] = o.daypart == "night"
    return o, s

o, s = load()
st.title("Zippto Night Owl")
f = st.sidebar
city = f.multiselect("City", sorted(o.city.unique()))
band = f.multiselect("Hour band", ["Night 00-04", "Morning 04-12", "Afternoon 12-18", "Evening 18-24"])
week = f.slider("Week (launch = week 9)", 1, 16, (9, 16))
group = f.multiselect("Experiment group", ["control", "free_delivery"])

# base: city + week only. v: all filters.
base = o[o.week.between(*week)]
sn = s[s.week.between(*week)]
if city:
    base, sn = base[base.city.isin(city)], sn[sn.city.isin(city)]
v = base
if band: v = v[v.band.isin(band)]
if group: v = v[v.experiment_group.isin(group)]

def kpis(v, base, sn):
    n = len(v)
    if not n: return None
    # Night store cost, shared by the selected fraction of night orders (empty nights count in full).
    night_all = base.night.sum()
    share = v.night.sum() / night_all if night_all else float(not (band or group))
    store = sn.store_cost.sum() * share
    per_cust = v.customer_id.value_counts()
    return {"Orders": n, "GMV (Rs)": v.gmv.sum(), "AOV (Rs)": v.gmv.mean(),
            "Margin/order (Rs)": ((v.net_revenue - v.rider_cost - v.packaging).sum() - store) / n,
            "Repeat rate %": 100 * (per_cust >= 2).mean(),
            "On-time %": 100 * (v.delivered_minutes <= v.promised_minutes).mean()}

k = kpis(v, base, sn)
if k is None:
    st.info("No orders for these filters."); st.stop()
for col, (name, val) in zip(st.columns(6), k.items()):
    col.metric(name, f"{val:,.0f}" if name in ("Orders", "GMV (Rs)") else f"{val:,.2f}")
st.caption("Margin excludes refunds. Night promise is 15 min, day is 10 min. Experiment groups only differ from 28 Sep.")

metric = st.selectbox("Weekly trend of", list(k))
rows = []
for w in range(week[0], week[1] + 1):
    for d in ("night", "day"):
        r = kpis(v[(v.week == w) & (v.daypart == d)], base[base.week == w], sn[sn.week == w] if d == "night" else sn.iloc[0:0])
        if r: rows.append({"week": w, "daypart": d, "value": r[metric]})
st.line_chart(pd.DataFrame(rows).pivot(index="week", columns="daypart", values="value"))

st.subheader("Drill down: city → store → orders")
def table(col):
    out = {}
    for key in sorted(v[col].unique()):
        r = kpis(v[v[col] == key], base[base[col] == key], sn[sn[col] == key])
        out[key] = r
    return pd.DataFrame(out).T.round(2)

st.dataframe(table("city"), width='stretch')
c = st.selectbox("City to open", sorted(v.city.unique()))
v, base, sn = v[v.city == c], base[base.city == c], sn[sn.city == c]
st.dataframe(table("store_id"), width='stretch')
store = st.selectbox("Store to open", sorted(v.store_id.unique()))
st.dataframe(v[v.store_id == store][["order_id", "ts_ist", "band", "experiment_group", "gmv", "discount",
    "delivery_fee", "promised_minutes", "delivered_minutes", "refund_gmv"]].sort_values("ts_ist", ascending=False).head(500),
    width='stretch', hide_index=True)
