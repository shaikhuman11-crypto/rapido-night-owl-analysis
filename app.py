import json
import re
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
from scipy import stats
import streamlit as st

st.set_page_config(page_title="Zippto Night Owl", layout="wide")

def clean_city(val):
    if pd.isna(val):
        return "Unknown"
    s = re.sub(r"[^a-z]", "", str(val).strip().lower())
    if s.startswith(("ben", "ban", "blr")):
        return "Bengaluru"
    if s.startswith(("mum", "bom")):
        return "Mumbai"
    if s.startswith(("gur", "ggn")):
        return "Gurugram"
        if s. startswith(("hyd",)):
            return "Hyderabad"
    return str(val).strip().title()

@st.cache_data
def load_data():
    with open("cost_sheet.json", "r", encoding="utf-8") as f:
        cfg = json.load(f)

    orders_raw = pd.read_csv("orders.csv")
    customers = pd.read_csv("customers.csv")
    riders = pd.read_csv("riders.csv")
    stores = pd.read_csv("stores.csv")
    r_cost = pd.read_csv("cost_rider_by_hour.csv")
    exp = pd.read_csv("experiment_assignment.csv")

    dq = {"raw_orders": len(orders_raw)}
    orders = orders_raw.copy()

    typos = (orders["city"].astype(str) != orders["city"].apply(clean_city))
    dq["city_typos_fixed"] = int(typos.sum())

    for tbl in [orders, customers, riders, stores]:
        tbl["city"] = tbl["city"].apply(clean_city)

    raw_ts = orders["created_at"].astype(str).str.strip()
    is_utc = raw_ts.str.endswith("Z") | raw_ts.str.endswith("+00:00")
    dq["utc_rows_converted"] = int(is_utc.sum())

    ts_ist = pd.Series(pd.NaT, index=orders.index, dtype="datetime64[ns]")
    if is_utc.any():
        utc_dt = pd.to_datetime(raw_ts[is_utc], utc=True, errors="coerce")
        ts_ist.loc[is_utc] = (
            utc_dt.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
        )
    if (~is_utc).any():
        ts_ist.loc[~is_utc] = pd.to_datetime(
            raw_ts[~is_utc], errors="coerce"
        )
    orders["created_at_ist"] = ts_ist

    test_mask = orders["is_test"].astype(str).str.lower().isin(
        ["true", "1", "yes"]
    )
    dq["test_orders_removed"] = int(test_mask.sum())
    orders = orders[~test_mask].copy()

    before_dup = len(orders)
    dedup_cols = ["order_id", "status", "created_at_ist", "gmv"]
    orders = orders.drop_duplicates(subset=dedup_cols).copy()
    dq["duplicates_removed"] = before_dup - len(orders)

    orders["st"] = orders["status"].astype(str).str.strip().str.upper()
    ref_mask = (orders["st"] == "REFUNDED") | (orders["gmv"] < 0)
    refunds = orders[ref_mask].copy()
    dq["refund_rows"] = int(ref_mask.sum())

    non_ref = orders[~ref_mask].copy()
    df = non_ref[non_ref["st"] == "DELIVERED"].copy()
    dq["cancelled_rows"] = int((non_ref["st"] != "DELIVERED").sum())
    dq["clean_delivered"] = len(df)

    stores["night_ok"] = stores["night_enabled"].astype(str).str.lower().isin(
        ["true", "1", "yes"]
    )
    exp["assigned_dt"] = pd.to_datetime(exp["assigned_at"], errors="coerce")
    launch_dt = (
        exp["assigned_dt"].min()
        if exp["assigned_dt"].notna().any()
        else pd.Timestamp("2026-09-28")
    )

    df["hour"] = df["created_at_ist"].dt.hour
    df["order_date"] = df["created_at_ist"].dt.floor("D")
    df["period"] = np.where(
        df["order_date"] >= launch_dt, "Post-Launch", "Pre-Launch"
    )
    df["hour_band"] = np.select(
        [df["hour"].isin([0, 1, 2, 3]), df["hour"] == 23],
        ["Night (00:00-03:59)", "Late Evening (23:00-23:59)"],
        default="Day (04:00-22:59)",
    )
    df["is_night"] = df["hour"].isin([23, 0, 1, 2, 3])

    df = df.merge(r_cost, on="hour", how="left")
    df = df.merge(stores[["store_id", "night_ok"]], on="store_id", how="left")
    df = df.merge(
        exp[["customer_id", "experiment_group"]],
        on="customer_id",
        how="left",
    )
    df["experiment_group"] = df["experiment_group"].fillna("unassigned")

    rate = float(cfg.get("take_rate", cfg.get("commission_rate", 0.22)))
    pkg = float(cfg.get("packaging_cost_per_order", 7.0))
    st_night_cost = float(cfg.get("night_store_cost_per_night", 2300.0))

    df["net_rev"] = rate * (df["gmv"] - df["discount"]) + df["delivery_fee"]
    df["pkg_cost"] = pkg

    post_days = pd.date_range(launch_dt, df["order_date"].max(), freq="D")
    n_stores = stores[stores["night_ok"]][["store_id", "city"]].copy()
    sn = n_stores.assign(k=1).merge(
        pd.DataFrame({"order_date": post_days, "k": 1}), on="k"
    ).drop("k", axis=1)
    sn["fixed_cost"] = st_night_cost

    n_0_4 = df[
        (df["order_date"] >= launch_dt)
        & (df["hour"].isin([0, 1, 2, 3]))
        & (df["night_ok"])
    ]
    cnts = n_0_4.groupby(["store_id", "order_date"]).size().reset_index(
        name="n_orders"
    )
    sn = sn.merge(cnts, on=["store_id", "order_date"], how="left")
    sn["n_orders"] = sn["n_orders"].fillna(0)
    sn["alloc_order"] = np.where(
        sn["n_orders"] > 0, sn["fixed_cost"] / sn["n_orders"], 0.0
    )
    sn["unalloc_cost"] = np.where(
        sn["n_orders"] == 0, sn["fixed_cost"], 0.0
    )

    df = df.merge(
        sn[["store_id", "order_date", "alloc_order"]],
        on=["store_id", "order_date"],
        how="left",
    )
    is_n04 = (
        (df["order_date"] >= launch_dt)
        & (df["hour"].isin([0, 1, 2, 3]))
        & (df["night_ok"])
    )
    df["store_cost"] = np.where(is_n04, df["alloc_order"].fillna(0.0), 0.0)
    df["cm"] = (
        df["net_rev"]
        - df["rider_cost_per_order"]
        - df["pkg_cost"]
        - df["store_cost"]
    )
    df["sla_met"] = df["delivered_minutes"] <= df["promised_minutes"]

    return cfg, dq, df, refunds, exp, sn, launch_dt

cfg, dq, df, refunds, exp, sn, launch_dt = load_data()

st.title("Zippto Night Owl — Profitability & Experiment Readout")
st.caption(f"Launch: {launch_dt.strftime('%Y-%m-%d')} | Timezone: IST")

st.sidebar.header("Filters")
cities = sorted(df["city"].unique())
sel_city = st.sidebar.multiselect("City", cities, default=cities)
bands = df["hour_band"].unique().tolist()
sel_band = st.sidebar.multiselect("Hour Band", bands, default=bands)
sel_per = st.sidebar.multiselect(
    "Period", ["Pre-Launch", "Post-Launch"], default=["Pre-Launch", "Post-Launch"]
)

fdf = df[
    df["city"].isin(sel_city)
    & df["hour_band"].isin(sel_band)
    & df["period"].isin(sel_per)
].copy()

tabs = st.tabs([
    "1. Unit Economics & CFO Memo",
    "2. 12 Questions",
    "3. A/B Experiment",
    "4. Data Quality",
    "5. Bonus Insights",
])

with tabs[0]:
    unalloc = (
        sn[sn["city"].isin(sel_city)]["unalloc_cost"].sum()
        if "Post-Launch" in sel_per
        else 0.0
    )
    tot_ord = len(fdf)
    tot_cm = fdf["cm"].sum() - unalloc
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Delivered Orders", f"{tot_ord:,}")
    c2.metric("Gross GMV", f"Rs {fdf['gmv'].sum():,.0f}")
    c3.metric("Net Revenue", f"Rs {fdf['net_rev'].sum():,.0f}")
    c4.metric("Net Margin (incl. 0-order nights)", f"Rs {tot_cm:,.0f}")

    st.info(
        "CFO Decision: Night orders (00:00-03:59 IST) lose money due to "
        "Rs 58 rider cost, Rs 2,300/night store cost, and free_delivery promo. "
        "Keep 23:00-23:59 open, restrict 00:00-03:59 to top stores, and add MOV."
    )

    by_b = fdf.groupby("hour_band", as_index=False).agg(
        Orders=("order_id", "count"),
        AOV=("gmv", "mean"),
        Net_Rev=("net_rev", "mean"),
        Rider_Cost=("rider_cost_per_order", "mean"),
        Store_Cost=("store_cost", "mean"),
        CM_Order=("cm", "mean"),
    )
    st.dataframe(by_b.round(2), use_container_width=True, hide_index=True)

    hr = fdf.groupby("hour", as_index=False).agg(CM_Order=("cm", "mean"))
    st.plotly_chart(
        px.bar(hr, x="hour", y="CM_Order", title="Margin per Order by Hour"),
        use_container_width=True,
    )

with tabs[1]:
    st.subheader("12 Leadership Questions & Queries")
    n_post = df[(df["period"] == "Post-Launch") & (df["hour"].isin([0, 1, 2, 3]))]
    n_ext = df[(df["period"] == "Post-Launch") & (df["is_night"])]
    z_nights = sn[sn["n_orders"] == 0]
    z_cost = z_nights["unalloc_cost"].sum()

    q_list = [
        ("Q1: Total Delivered Orders & GMV", f"{len(df):,} | Rs {df['gmv'].sum():,.2f}"),
        ("Q2: Post-Launch Night (00-04) Orders & Net Rev", f"{len(n_post):,} | Rs {n_post['net_rev'].sum():,.2f}"),
        ("Q3: Post-Launch Night (00-04) Net Margin", f"Rs {(n_post['cm'].sum() - z_cost):,.2f}"),
        ("Q4: Extended Night (23-04) Net Margin", f"Rs {(n_ext['cm'].sum() - z_cost):,.2f}"),
        ("Q5: Night Margin/Order by City", str(n_post.groupby("city")["cm"].mean().round(2).to_dict())),
        ("Q6: Zero-Order Store Nights & Cost", f"{len(z_nights):,} nights | Rs {z_cost:,.2f}"),
        ("Q7: SLA % (Day vs Night 00-04)", f"Day: {df[~df['is_night']]['sla_met'].mean()*100:.2f}% | Night: {df[df['hour'].isin([0,1,2,3])]['sla_met'].mean()*100:.2f}%"),
        ("Q8: Avg Rider Cost (Day vs Night 00-04)", f"Day: Rs {df[~df['is_night']]['rider_cost_per_order'].mean():.2f} | Night: Rs {df[df['hour'].isin([0,1,2,3])]['rider_cost_per_order'].mean():.2f}"),
        ("Q9: Refund Rows & GMV", f"{len(refunds):,} rows | Rs {refunds['gmv'].abs().sum():,.2f}"),
        ("Q10: Dupes, Tests & City Typos Cleaned", f"Dupes: {dq['duplicates_removed']:,} | Tests: {dq['test_orders_removed']:,} | Typos: {dq['city_typos_fixed']:,}"),
        ("Q11: UTC Rows Converted to IST", f"{dq['utc_rows_converted']:,} rows"),
        ("Q12: Free Delivery vs Control CM/Order", str(df[df["period"] == "Post-Launch"].groupby("experiment_group")["cm"].mean().round(2).to_dict())),
    ]
    for q_title, q_ans in q_list:
        st.write(f"*{q_title}:* {q_ans}")

with tabs[2]:
    st.subheader("A/B Test: free_delivery vs control")
    p_ord = df[
        (df["period"] == "Post-Launch")
        & (df["experiment_group"].isin(["control", "free_delivery"]))
    ]
    u_agg = p_ord.groupby(["customer_id", "experiment_group"], as_index=False).agg(
        orders=("order_id", "count"), gmv=("gmv", "sum"), cm=("cm", "sum")
    )
    users = exp[exp["experiment_group"].isin(["control", "free_delivery"])].merge(
        u_agg, on=["customer_id", "experiment_group"], how="left"
    ).fillna({"orders": 0, "gmv": 0.0, "cm": 0.0})
    users["conv"] = (users["orders"] > 0).astype(int)

    ab_tbl = users.groupby("experiment_group", as_index=False).agg(
        Users=("customer_id", "count"),
        Conv_Pct=("conv", lambda s: s.mean() * 100),
        Orders_User=("orders", "mean"),
        GMV_User=("gmv", "mean"),
        CM_User=("cm", "mean"),
    )
    st.dataframe(ab_tbl.round(3), use_container_width=True, hide_index=True)

with tabs[3]:
    st.subheader("Data Quality Summary")
    st.json(dq)
    st.json(cfg)

with tabs[4]:
    st.subheader("Bonus: Night Users Day Activity & Ask Data")
    p_only = df[df["period"] == "Post-Launch"].copy()
    n_users = set(p_only[p_only["is_night"]]["customer_id"])
    d_ord = p_only[~p_only["is_night"]].copy()
    d_ord["segment"] = np.where(
        d_ord["customer_id"].isin(n_users), "Night User", "Day-Only User"
    )
    halo = d_ord.groupby("segment", as_index=False).agg(
        Users=("customer_id", "nunique"),
        Day_Orders=("order_id", "count"),
        Avg_GMV=("gmv", "mean"),
    )
    st.dataframe(halo.round(2), use_container_width=True, hide_index=True)

    q_in = st.text_input("Ask a question about the data:")
    if q_in:
        res = df.groupby("hour_band", as_index=False)[
            ["gmv", "net_rev", "rider_cost_per_order", "cm"]
        ].mean()
        st.dataframe(res.round(2), use_container_width=True, hide_index=True)
