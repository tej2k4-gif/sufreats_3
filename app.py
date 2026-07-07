"""
SufraEats Analytics Dashboard
=============================
A single-file Streamlit entrypoint. All data logic lives in utils/load_data.py,
all metric definitions in utils/calculations.py, all figures in utils/charts.py -
this file is just layout + wiring.

Run locally:   streamlit run app.py
"""

import streamlit as st
import pandas as pd
import numpy as np

from utils.load_data import load_and_prepare, get_data_quality_summary, DELAY_THRESHOLD_MIN
from utils import calculations as calc
from utils import charts as ch

# ----------------------------------------------------------------------
# Page config + custom header styling
# ----------------------------------------------------------------------

st.set_page_config(page_title="SufraEats Analytics", page_icon="🍽️", layout="wide", initial_sidebar_state="expanded")

st.markdown("""
<style>
    .block-container { padding-top: 1.5rem; }
    #MainMenu, footer { visibility: hidden; }

    .sufra-header {
        background: linear-gradient(120deg, #3D5A80 0%, #98467A 55%, #E07A5F 100%);
        padding: 1.6rem 2rem;
        border-radius: 14px;
        margin-bottom: 1.4rem;
        box-shadow: 0 4px 18px rgba(0,0,0,0.18);
    }
    .sufra-header h1 {
        color: #FFFFFF; font-size: 2rem; font-weight: 800; margin: 0;
        letter-spacing: -0.5px;
    }
    .sufra-header p {
        color: #F2CC8F; margin: 0.2rem 0 0 0; font-size: 0.95rem; font-weight: 400;
    }
    div[data-testid="stMetric"] {
        background: rgba(129,178,154,0.08);
        border: 1px solid rgba(129,178,154,0.25);
        border-radius: 10px;
        padding: 0.8rem 1rem;
    }
    .stTabs [data-baseweb="tab"] { font-weight: 600; }
</style>
<div class="sufra-header">
    <h1>🍽️ SufraEats Analytics</h1>
    <p>Dubai food-delivery performance, zone intelligence &amp; growth strategy</p>
</div>
""", unsafe_allow_html=True)

# ----------------------------------------------------------------------
# Load data
# ----------------------------------------------------------------------

df_all = load_and_prepare()

if df_all.empty:
    st.error(
        "⚠️ Couldn't load the dashboard data. Make sure `data/cleaned_orders.csv` and "
        "`data/sufraeats_restaurants_cleaned.csv` exist and aren't empty, then refresh the page."
    )
    st.stop()

# ----------------------------------------------------------------------
# Sidebar filters
# ----------------------------------------------------------------------

st.sidebar.header("🔎 Filters")

min_date, max_date = df_all["date"].min().date(), df_all["date"].max().date()
date_range = st.sidebar.date_input("Date range", value=(min_date, max_date), min_value=min_date, max_value=max_date)
if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = min_date, max_date

zones = st.sidebar.multiselect("Zone", sorted(df_all["zone"].unique()), default=[])
cuisines = st.sidebar.multiselect("Cuisine", sorted(df_all["cuisine"].unique()), default=[])
statuses = st.sidebar.multiselect("Order status", sorted(df_all["order_status"].unique()), default=[])
customer_types = st.sidebar.multiselect("Customer type", sorted(df_all["customer_type"].unique()), default=[])
channels = st.sidebar.multiselect("Order channel", sorted(df_all["order_channel"].unique()), default=[])

df = df_all[(df_all["date_only"] >= start_date) & (df_all["date_only"] <= end_date)]
if zones:
    df = df[df["zone"].isin(zones)]
if cuisines:
    df = df[df["cuisine"].isin(cuisines)]
if statuses:
    df = df[df["order_status"].isin(statuses)]
if customer_types:
    df = df[df["customer_type"].isin(customer_types)]
if channels:
    df = df[df["order_channel"].isin(channels)]

st.sidebar.caption(f"Showing **{len(df):,}** of {len(df_all):,} orders")

if df.empty:
    st.warning("No orders match the current filters. Try widening your selection in the sidebar.")
    st.stop()

# Reusable color maps built once, shared across every tab/chart
ZONE_COLORS = ch.build_color_map(df_all["zone"])
CUISINE_COLORS = ch.build_color_map(df_all["cuisine"])

# ----------------------------------------------------------------------
# Tabs (Phases 2-7)
# ----------------------------------------------------------------------

tab_overview, tab_zone, tab_customer, tab_ops, tab_finance, tab_strategy, tab_raw = st.tabs([
    "📊 Executive Overview", "🗺️ Zone Intelligence", "🍽️ Restaurants & Customers",
    "🚚 Operations", "💰 Financial", "🎯 Strategy", "📄 Raw Data",
])

# ============================== TAB 1: EXECUTIVE OVERVIEW ==============================
with tab_overview:
    result = calc.kpis_with_deltas(df)
    k, d = result["current"], result["deltas"]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Net Revenue (AED)", f"{k['net_revenue']:,.0f}",
              f"{d['net_revenue']:+.1f}% vs prior period" if d.get("net_revenue") is not None else None)
    c2.metric("GMV (AED)", f"{k['gmv']:,.0f}",
              f"{d['gmv']:+.1f}%" if d.get("gmv") is not None else None)
    c3.metric("Total Orders", f"{k['total_orders']:,}",
              f"{d['total_orders']:+.1f}%" if d.get("total_orders") is not None else None)
    c4.metric("Avg Basket Value (AED)", f"{k['avg_basket_value']:,.1f}",
              f"{d['avg_basket_value']:+.1f}%" if d.get("avg_basket_value") is not None else None)

    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Order Success Rate", f"{k['success_rate']:.1f}%",
              f"{d['success_rate']:+.1f} pp" if d.get("success_rate") is not None else None)
    c6.metric("Cancellation Rate", f"{k['cancellation_rate']:.1f}%",
              f"{d['cancellation_rate']:+.1f} pp" if d.get("cancellation_rate") is not None else None,
              delta_color="inverse")
    c7.metric("Avg Rating", f"{k['avg_rating']:.2f} / 5" if not np.isnan(k['avg_rating']) else "N/A",
              f"{d['avg_rating']:+.2f}" if d.get("avg_rating") is not None else None)
    c8.metric("Unique Customers", f"{k['unique_customers']:,}",
              f"{d['unique_customers']:+.1f}%" if d.get("unique_customers") is not None else None)

    st.divider()
    trend = calc.daily_trend(df)
    trend["date"] = pd.to_datetime(trend["date"])
    st.plotly_chart(ch.dual_axis_trend(trend), use_container_width=True)

    col_a, col_b = st.columns([2, 1])
    with col_a:
        st.plotly_chart(ch.line_trend_chart(trend, "orders", "Daily Order Volume", color="#3D5A80"),
                         use_container_width=True)
    with col_b:
        st.markdown("#### 📝 Executive Summary")
        for bullet in calc.executive_summary_bullets(df):
            st.markdown(f"- {bullet}")

# ============================== TAB 2: ZONE INTELLIGENCE ==============================
with tab_zone:
    zone_df = calc.zone_profitability(df)
    zone_scored = calc.dubai_investment_score(zone_df)

    st.plotly_chart(ch.zone_investment_map(zone_scored), use_container_width=True)

    col_a, col_b = st.columns(2)
    with col_a:
        st.plotly_chart(ch.zone_bar_chart(zone_df, ZONE_COLORS), use_container_width=True)
    with col_b:
        st.plotly_chart(ch.zone_heatmap(df), use_container_width=True)

    st.markdown("#### 🏆 Dubai Investment Score by Zone")
    st.caption(
        "A transparent, rules-based composite (0-100): 35% net revenue · 25% revenue "
        "per restaurant · 20% avg rating · 20% success rate. Not a trained ML model - "
        "weights are business assumptions you can tune in `utils/calculations.py`."
    )
    display_cols = ["zone", "investment_score", "net_revenue", "orders", "restaurants", "avg_rating", "success_rate"]
    st.dataframe(zone_scored[display_cols].style.format({
        "investment_score": "{:.1f}", "net_revenue": "{:,.0f}", "avg_rating": "{:.2f}", "success_rate": "{:.1f}%",
    }), use_container_width=True, hide_index=True)

    st.markdown("#### 💡 Investment Recommendations")
    for _, row in zone_scored.iterrows():
        st.markdown(f"**{row['zone']}** ({row['investment_score']:.0f}/100) — {calc.investment_recommendation(row)}")

# ============================== TAB 3: RESTAURANTS & CUSTOMERS ==============================
with tab_customer:
    st.markdown("#### 🏅 Restaurant Rankings")
    top_n = st.slider("Number of restaurants to show", 5, 30, 15)
    rank_df = calc.restaurant_rankings(df, top_n=top_n)
    st.plotly_chart(ch.restaurant_ranking_bar(rank_df, CUISINE_COLORS), use_container_width=True)

    st.divider()
    col_a, col_b = st.columns(2)
    with col_a:
        seg_df = calc.customer_segments(df)
        if not seg_df.empty:
            st.plotly_chart(ch.customer_segment_treemap(seg_df), use_container_width=True)
        else:
            st.info("Not enough delivered orders in this selection to build customer segments.")
    with col_b:
        rt_df = calc.repeat_customer_trend(df)
        if not rt_df.empty:
            st.plotly_chart(ch.repeat_trend_area(rt_df), use_container_width=True)

    with st.expander("ℹ️ How customer segments are defined (RFM)"):
        st.markdown(
            "- **Recency**: days since a customer's last delivered order\n"
            "- **Frequency**: number of delivered orders\n"
            "- **Monetary**: total spend on delivered orders\n\n"
            "Each is split into thirds (1-3) and combined into a score. "
            "High scores across all three = **Champions**; recent-but-infrequent = **New**; "
            "used to be frequent but haven't ordered recently = **At Risk**."
        )

# ============================== TAB 4: OPERATIONS ==============================
with tab_ops:
    st.info(
        f"ℹ️ The dataset has no rider ID or fleet-size column, so true rider utilization "
        f"can't be computed. Below, 'hourly load' is used as a proxy for operational strain. "
        f"Delays are flagged at **> {DELAY_THRESHOLD_MIN} min** and exclude rows with "
        f"impossible delivery times (negative or > {120} min), which are data-entry errors, not real delays."
    )
    perf_df = calc.delivery_performance(df)
    col_a, col_b = st.columns(2)
    with col_a:
        st.plotly_chart(ch.delivery_time_bar(perf_df, ZONE_COLORS), use_container_width=True)
    with col_b:
        st.plotly_chart(ch.status_donut(df), use_container_width=True)

    load_df = calc.hourly_load(df)
    st.plotly_chart(ch.hourly_load_line(load_df, ZONE_COLORS), use_container_width=True)

    breakdown_df = calc.cancellation_refund_breakdown(df)
    st.plotly_chart(ch.cancellation_grouped_bar(breakdown_df), use_container_width=True)

# ============================== TAB 5: FINANCIAL ==============================
with tab_finance:
    leakage = calc.profit_leakage_summary(df)
    c1, c2, c3 = st.columns(3)
    c1.metric("Discount Leakage (AED)", f"{leakage.get('Discount leakage', 0):,.0f}")
    c2.metric("Refund Leakage (AED)", f"{leakage.get('Refund leakage', 0):,.0f}")
    c3.metric("Cancelled GMV - Opportunity Cost (AED)", f"{leakage.get('Cancelled GMV (opportunity cost)', 0):,.0f}")

    wf_df = calc.waterfall_components(df)
    st.plotly_chart(ch.waterfall_chart(wf_df), use_container_width=True)

    col_a, col_b = st.columns(2)
    with col_a:
        disc_df = calc.discount_effectiveness(df)
        st.plotly_chart(ch.discount_effectiveness_bar(disc_df), use_container_width=True)
    with col_b:
        flow_df = calc.sankey_flow(df)
        sankey_fig = ch.revenue_sankey(flow_df)
        if sankey_fig:
            st.plotly_chart(sankey_fig, use_container_width=True)

# ============================== TAB 6: STRATEGY ==============================
with tab_strategy:
    cuisine_df = calc.cuisine_recommendations(df)
    col_a, col_b = st.columns(2)
    with col_a:
        st.plotly_chart(ch.cuisine_sunburst(cuisine_df, CUISINE_COLORS), use_container_width=True)
    with col_b:
        st.plotly_chart(ch.expansion_scatter(cuisine_df, CUISINE_COLORS), use_container_width=True)

    st.markdown("#### 🍜 Cuisine Expansion Recommendations")
    st.dataframe(
        cuisine_df[["cuisine", "expansion_score", "demand_per_restaurant", "revenue_per_restaurant", "avg_rating"]]
        .style.format({"expansion_score": "{:.1f}", "demand_per_restaurant": "{:.1f}",
                        "revenue_per_restaurant": "{:,.0f}", "avg_rating": "{:.2f}"}),
        use_container_width=True, hide_index=True,
    )

    st.markdown("#### 🗺️ Zone Whitespace (expand where investment score is high, coverage is thin)")
    zone_ws = calc.expansion_whitespace(calc.dubai_investment_score(calc.zone_profitability(df)))
    st.dataframe(
        zone_ws[["zone", "investment_score", "restaurants", "restaurants_per_1k_orders"]]
        .style.format({"investment_score": "{:.1f}", "restaurants_per_1k_orders": "{:.2f}"}),
        use_container_width=True, hide_index=True,
    )

    top_cuisine = cuisine_df.iloc[0]["cuisine"] if not cuisine_df.empty else "N/A"
    top_zone = zone_ws.iloc[0]["zone"] if not zone_ws.empty else "N/A"
    st.success(
        f"**Final recommendation:** prioritize **{top_cuisine}** cuisine partners in **{top_zone}** - "
        f"the combination with the strongest demand-per-restaurant, revenue efficiency, and satisfaction "
        f"signals in the current filter selection."
    )

# ============================== TAB 7: RAW DATA ==============================
with tab_raw:
    st.markdown("#### 🔬 Data Quality Summary")
    dq = get_data_quality_summary(df)
    dq_cols = st.columns(4)
    for i, (label, val) in enumerate(dq.items()):
        dq_cols[i % 4].metric(label, val if not isinstance(val, float) else f"{val:,.2f}")

    st.divider()
    st.markdown("#### 📄 Filtered Order Data")
    search = st.text_input("Search (restaurant name, customer ID, cuisine, zone...)")
    display_df = df.drop(columns=["date_only", "month_period", "week_period"], errors="ignore")
    if search:
        mask = display_df.astype(str).apply(lambda col: col.str.contains(search, case=False, na=False)).any(axis=1)
        display_df = display_df[mask]
    st.dataframe(display_df, use_container_width=True, height=420)
    st.download_button("⬇️ Download filtered data as CSV", display_df.to_csv(index=False),
                        file_name="sufraeats_filtered.csv", mime="text/csv")
