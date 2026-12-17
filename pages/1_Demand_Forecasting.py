import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.dashboard_data import get_data
from src.data_processing import daily_product_store_series
from src.forecasting import MAX_FORECAST_HORIZON_DAYS, MODELS
from src.dashboard_data import get_forecast_report


st.set_page_config(page_title="Demand Forecasting", page_icon="📈", layout="wide")
st.title("Demand Forecasting")
st.caption("30-day product-store forecasts using observed Units Sold only.")
data = get_data()

with st.sidebar:
    product_id = st.selectbox("Product", sorted(data["Product ID"].unique().tolist()))
    store_id = st.selectbox("Store", sorted(data["Store ID"].unique().tolist()))

series = daily_product_store_series(data, product_id, store_id)


report = get_forecast_report(series, horizon=MAX_FORECAST_HORIZON_DAYS)
if report["reason"]:
    st.warning(report["reason"])
st.metric("Selected model", report["selected_model"])

if report["validation_scores"]:
    rows = []
    for model in MODELS:
        rows.append(
            {
                "Model": model,
                "Validation MAE": report["validation_scores"][model]["MAE"],
                "Validation WAPE (%)": report["validation_scores"][model]["WAPE"],
                "Test MAE": report["test_scores"][model]["MAE"],
                "Test WAPE (%)": report["test_scores"][model]["WAPE"],
            }
        )
    comparison = pd.DataFrame(rows)
    st.subheader("Model comparison")
    st.dataframe(comparison.round(2), width="stretch", hide_index=True)
    selected_test = report["test_scores"][report["selected_model"]]
    metrics = st.columns(2)
    metrics[0].metric("Selected model test MAE", f"{selected_test['MAE']:.2f} units/day")
    metrics[1].metric(
        "Selected model test WAPE",
        "N/A (zero test demand)" if selected_test["WAPE"] is None else f"{selected_test['WAPE']:.1f}%",
    )
    st.caption(
        "The model is selected using the validation period. Test results are reported only on "
        "the later, unseen 30 days. Future observations are not used to create either set of "
        "holdout predictions."
    )

figure = go.Figure()
test_predictions = report["test_predictions"]
if not test_predictions.empty:
    test_start = pd.Timestamp(test_predictions["Date"].min())
    history = series.loc[series.index < test_start].tail(180)
    figure.add_trace(go.Scatter(x=history.index, y=history.values, name="Historical units sold"))
    figure.add_trace(
        go.Scatter(x=test_predictions["Date"], y=test_predictions["Actual"], name="Test actual")
    )
    figure.add_trace(
        go.Scatter(
            x=test_predictions["Date"],
            y=test_predictions[report["selected_model"]],
            name="Test prediction",
            line={"dash": "dash"},
        )
    )
else:
    history = series.tail(180)
    figure.add_trace(go.Scatter(x=history.index, y=history.values, name="Historical units sold"))
future = report["future"].head(30).copy()
figure.add_trace(
    go.Scatter(
        x=future["Date"],
        y=future["Forecast"],
        name="30-day forecast",
        line={"dash": "dot"},
    )
)
figure.update_layout(
    title=f"{product_id} at {store_id}: historical demand, holdout, and future forecast",
    xaxis_title="Date",
    yaxis_title="Units sold (demand proxy)",
    hovermode="x unified",
)
st.plotly_chart(figure, width="stretch")

st.subheader("Future 30-day forecast")
st.dataframe(future, width="stretch", hide_index=True)
download = future.assign(**{"Product ID": product_id, "Store ID": store_id})
st.download_button(
    "Download forecast CSV",
    download.to_csv(index=False).encode("utf-8"),
    file_name=f"forecast_{product_id}_{store_id}.csv",
    mime="text/csv",
)
st.info(
    "Business interpretation: use the forecast as a short-term planning estimate, not a "
    "guarantee. The series is noisy synthetic sales data, so compare the holdout error with "
    "the operational tolerance before relying on it."
)
