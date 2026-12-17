import pandas as pd
import streamlit as st

from src.dashboard_data import get_data, get_product_store_forecasts
from src.inventory_management import (
    DEMAND_METHODS,
    FORECASTED_DEMAND,
    calculate_inventory_metrics,
)
from src.forecasting import MAX_FORECAST_HORIZON_DAYS


st.set_page_config(page_title="Inventory Management", page_icon="📦", layout="wide")
st.title("Inventory Management")
st.caption(
    "Recommendations use the latest on-hand snapshot and either forecasted or recent "
    "historical demand."
)
data = get_data()

with st.sidebar:
    lead_time = st.slider(
        "Supplier lead time (days)", min_value=1, max_value=30, value=7, key="inventory_lead_time"
    )
    service_level = st.slider(
        "Target service level",
        min_value=0.50,
        max_value=0.99,
        value=0.95,
        step=0.01,
        key="inventory_service_level",
    )
    coverage = st.slider(
        "Target inventory coverage (days)",
        min_value=7,
        max_value=90,
        value=30,
        key="inventory_coverage",
    )
    demand_method = st.radio(
        "Demand estimation method",
        DEMAND_METHODS,
        index=DEMAND_METHODS.index(FORECASTED_DEMAND),
        key="inventory_demand_method",
    )

st.write(f"**Demand basis:** {demand_method}")
if demand_method == FORECASTED_DEMAND:
    st.caption(
        "Forecast-selected Moving Average or Holt-Winters predictions drive lead-time demand, "
        "target stock, coverage, and stockout risk. Cached forecasts cover up to 90 days, the "
        "page's maximum coverage setting; calculations use only the required forecast days and "
        "never extrapolate beyond the generated horizon."
    )
else:
    st.caption(
        "Historical mode uses average daily Units Sold over the most recent 30 calendar days."
    )

filters = st.columns(2)
selected_stores = filters[0].multiselect(
    "Stores",
    sorted(data["Store ID"].unique()),
    default=sorted(data["Store ID"].unique()),
    key="inventory_stores",
)
selected_products = filters[1].multiselect(
    "Products",
    sorted(data["Product ID"].unique()),
    default=sorted(data["Product ID"].unique()),
    key="inventory_products",
)

selected_data = data.loc[
    data["Store ID"].isin(selected_stores)
    & data["Product ID"].isin(selected_products)
].copy()
if selected_data.empty:
    st.info("Select at least one product and one store to calculate recommendations.")
    st.stop()

forecasts = None
if demand_method == FORECASTED_DEMAND:
    forecasts = get_product_store_forecasts(selected_data, MAX_FORECAST_HORIZON_DAYS)

recommendations = calculate_inventory_metrics(
    selected_data,
    lead_time_days=lead_time,
    service_level=service_level,
    target_coverage_days=coverage,
    demand_method=demand_method,
    forecasts=forecasts,
)

selected_statuses = st.multiselect(
    "Inventory status",
    ["Replenishment required", "Healthy inventory", "Potential overstock"],
    default=["Replenishment required", "Healthy inventory", "Potential overstock"],
    key="inventory_statuses",
)
visible = recommendations.loc[
    recommendations["Inventory Status"].isin(selected_statuses)
].copy()
status_counts = visible["Inventory Status"].value_counts()
runout_count = int(visible["Run-out Before Lead Time"].sum())
kpis = st.columns(4)
kpis[0].metric("Visible product-store pairs", f"{len(visible):,}")
kpis[1].metric(
    "Visible replenishment required", f"{int(status_counts.get('Replenishment required', 0)):,}"
)
kpis[2].metric("Visible potential overstock", f"{int(status_counts.get('Potential overstock', 0)):,}")
kpis[3].metric("Visible may run out before lead time", f"{runout_count:,}")

st.caption(
    "KPI cards, table, and export below all use the current store, product, and status filters. "
    "Status rules: replenish when on-hand inventory is at or below reorder point; potential "
    "overstock when inventory exceeds target stock; otherwise healthy. Target stock uses the "
    "greater of target coverage and lead time, plus safety stock. Run-out flags are estimates, "
    "not confirmed historical stockouts."
)
visible["Run-out Before Lead Time"] = visible["Run-out Before Lead Time"].map(
    {True: "Yes", False: "No"}
)
st.dataframe(visible.round(2), width="stretch", hide_index=True)
st.caption(
    "Safety stock = Z × historical daily demand standard deviation (latest 90 days) × "
    "√lead time. Reorder point = expected demand over lead time + safety stock. Days of "
    "inventory = on-hand ÷ selected-method average daily demand; blank when demand is zero."
)

csv_data = visible.assign(
    **{"Run-out Before Lead Time": visible["Run-out Before Lead Time"].map({"Yes": True, "No": False})}
).to_csv(index=False).encode("utf-8")
st.download_button(
    "Download filtered replenishment recommendations",
    csv_data,
    file_name="inventory_recommendations.csv",
    mime="text/csv",
)
st.warning(
    "Inventory Level is a synthetic on-hand snapshot. On-hand is used as inventory position "
    "because reliable outstanding-order and backorder data are not provided. Lead time, service "
    "level, and coverage are adjustable planning assumptions."
)
