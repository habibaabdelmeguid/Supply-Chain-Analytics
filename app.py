import plotly.express as px
import streamlit as st

from src.dashboard_data import get_data
from src.data_processing import quality_summary
from src.sales_analysis import (
    abc_classification,
    daily_sales,
    filter_sales_data,
    monthly_sales,
    promotion_comparison,
    sales_by_category,
    sales_by_store,
    sales_summary,
    seasonality,
    slow_products,
    top_products,
)


st.set_page_config(page_title="Supply Chain Analytics", page_icon="📦", layout="wide")


data = get_data()
st.title("Supply Chain Analytics & Demand Forecasting")
st.caption("A practical retail decision-support dashboard | Synthetic Kaggle dataset")
st.warning(
    "Category labels are not stable product attributes in this file: the same Product ID is "
    "recorded under multiple categories. Category charts and category filters describe row-level "
    "labels, not verified product assortment."
)

with st.sidebar:
    st.header("Sales filters")
    date_min = data["Date"].min().date()
    date_max = data["Date"].max().date()
    date_range = st.date_input(
        "Date range",
        value=(date_min, date_max),
        min_value=date_min,
        max_value=date_max,
    )
    store = st.selectbox("Store", ["All"] + sorted(data["Store ID"].unique().tolist()))
    product = st.selectbox("Product", ["All"] + sorted(data["Product ID"].unique().tolist()))
    category = st.selectbox(
        "Recorded category label", ["All"] + sorted(data["Category"].unique().tolist())
    )

if isinstance(date_range, (tuple, list)):
    start_date = date_range[0] if len(date_range) > 0 else None
    end_date = date_range[1] if len(date_range) > 1 else None
else:
    start_date = date_range
    end_date = date_range
filtered = filter_sales_data(
    data,
    start_date=start_date,
    end_date=end_date,
    store_id=None if store == "All" else store,
    product_id=None if product == "All" else product,
    category=None if category == "All" else category,
)

st.header("Sales Analysis")
if filtered.empty:
    st.info("No sales records match the selected filters.")
    st.stop()

summary = sales_summary(filtered)
kpi_columns = st.columns(4)
kpi_columns[0].metric("Estimated sales value", f"{summary['revenue']:,.0f}")
kpi_columns[1].metric("Units sold", f"{summary['units_sold']:,}")
kpi_columns[2].metric("Products in filtered records", f"{summary['products']:,}")
kpi_columns[3].metric("Stores", f"{summary['stores']:,}")

daily = daily_sales(filtered)
monthly = monthly_sales(filtered)
category_sales = sales_by_category(filtered)
store_sales = sales_by_store(filtered)
products = top_products(filtered)
slow_moving = slow_products(filtered)
seasonal = seasonality(filtered)
promotion = promotion_comparison(filtered)
abc = abc_classification(filtered)

left, right = st.columns(2)
with left:
    st.subheader("Daily sales revenue")
    st.plotly_chart(
        px.line(daily, x="Date", y="revenue", labels={"Date": "Date", "revenue": "Sales value (price units)"}),
        width="stretch",
    )
with right:
    st.subheader("Monthly sales")
    st.plotly_chart(
        px.line(monthly, x="month", y="revenue", markers=True, labels={"month": "Month", "revenue": "Sales value (price units)"}),
        width="stretch",
    )

left, right = st.columns(2)
with left:
    st.subheader("Sales by category")
    st.plotly_chart(
        px.bar(category_sales, x="Category", y="revenue", color="Category", labels={"revenue": "Sales value (price units)"}),
        width="stretch",
    )
with right:
    st.subheader("Sales by store")
    st.plotly_chart(
        px.bar(store_sales, x="store_id", y="revenue", color="store_id", labels={"store_id": "Store", "revenue": "Sales value (price units)"}),
        width="stretch",
    )

left, right = st.columns(2)
with left:
    st.subheader("Top-selling products")
    st.plotly_chart(
        px.bar(products.sort_values("units_sold"), x="units_sold", y="product_id", orientation="h", labels={"product_id": "Product", "units_sold": "Units sold"}),
        width="stretch",
    )
with right:
    st.subheader("Slow-moving products")
    st.plotly_chart(
        px.bar(slow_moving.sort_values("units_sold", ascending=False), x="units_sold", y="product_id", orientation="h", labels={"product_id": "Product", "units_sold": "Units sold"}),
        width="stretch",
    )

st.subheader("Average daily units by calendar month")
st.plotly_chart(
    px.bar(seasonal, x="month", y="average_daily_units", labels={"month": "Month", "average_daily_units": "Average units"}),
    width="stretch",
)

st.subheader("Promotion comparison")
st.plotly_chart(
    px.bar(promotion, x="promotion_status", y="average_units_per_record", color="promotion_status", labels={"promotion_status": "", "average_units_per_record": "Average units per record"}),
    width="stretch",
)

st.subheader("ABC product classification")
st.caption(
    "A: first 80% of cumulative estimated sales value; B: next 15%; C: remaining value. "
    "Computed per Product ID on the currently filtered rows, so category filters produce "
    "row-label-specific results rather than stable category ownership."
)
st.dataframe(abc, width="stretch", hide_index=True)

with st.expander("Dataset quality and interpretation"):
    quality = quality_summary(data)
    st.write(
        f"{quality['rows']:,} daily product-store records from {quality['start_date']} to "
        f"{quality['end_date']}; {quality['products']} products and {quality['stores']} stores. "
        f"Missing values: {quality['missing_values']:,}; duplicate product-store dates: "
        f"{quality['duplicate_keys']:,}. The supplied Demand Forecast contains "
        f"{quality['negative_provided_forecasts']:,} negative values and is excluded from all "
        f"forecasting models. {quality['products_with_multiple_categories']} of "
        f"{quality['products']} products span multiple recorded categories, affecting "
        f"{quality['observations_for_products_with_multiple_categories']:,} observations; "
        f"{quality['product_store_pairs_with_multiple_categories']} of "
        f"{quality['products'] * quality['stores']} product-store pairs have multiple categories. "
        "Category and Seasonality labels are treated as recorded row-level descriptors."
    )
    st.caption(
        "Estimated sales value = Units Sold × Price. The data does not clarify whether Price is "
        "pre- or post-discount, so no discount is applied and no currency is assumed. Units sold "
        "are a demand proxy; the data is synthetic, not observed retail transactions."
    )
