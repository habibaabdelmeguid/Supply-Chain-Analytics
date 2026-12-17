from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from src.data_processing import daily_product_store_series, load_data
from src.forecasting import MAX_FORECAST_HORIZON_DAYS, forecast_report
from src.inventory_management import (
    FORECASTED_DEMAND,
    HISTORICAL_DEMAND,
    calculate_inventory_metrics,
)
from src.sales_analysis import sales_summary


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_sales_dashboard_kpis_match_filtered_backend_results() -> None:
    data = load_data()
    expected = sales_summary(data)
    app = AppTest.from_file(str(PROJECT_ROOT / "app.py"), default_timeout=90).run()

    assert not app.exception
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Estimated sales value"] == f"{expected['revenue']:,.0f}"
    assert metrics["Units sold"] == f"{expected['units_sold']:,}"
    assert metrics["Products in filtered records"] == f"{expected['products']:,}"
    assert metrics["Stores"] == f"{expected['stores']:,}"


def test_forecasting_page_displays_backend_model_and_test_scores() -> None:
    data = load_data()
    series = daily_product_store_series(data, "P0001", "S001")
    expected = forecast_report(series, horizon=MAX_FORECAST_HORIZON_DAYS)
    app = AppTest.from_file(
        str(PROJECT_ROOT / "pages" / "1_Demand_Forecasting.py"),
        default_timeout=90,
    ).run()

    assert not app.exception
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Selected model"] == expected["selected_model"]
    score = expected["test_scores"][expected["selected_model"]]
    assert f"{score['MAE']:.2f}" in metrics["Selected model test MAE"]
    assert f"{score['WAPE']:.1f}%" in metrics["Selected model test WAPE"]
    assert len(app.get("plotly_chart")) == 1
    assert pd.DatetimeIndex(expected["test_predictions"]["Date"]).equals(series.index[-30:])


def test_inventory_page_uses_backend_forecast_and_filtered_metrics() -> None:
    data = load_data()
    series = daily_product_store_series(data, "P0001", "S001")
    report = forecast_report(series, horizon=MAX_FORECAST_HORIZON_DAYS)
    app = AppTest.from_file(
        str(PROJECT_ROOT / "pages" / "2_Inventory_Management.py"),
        default_timeout=180,
    )
    app.session_state["inventory_stores"] = ["S001"]
    app.session_state["inventory_products"] = ["P0001"]
    app.run()

    assert not app.exception
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Visible product-store pairs"] == "1"
    assert len(app.dataframe) == 1
    table = app.dataframe[0].value
    inventory = table.iloc[0]
    assert inventory["Demand Estimation Method"] == "Forecasted demand"
    assert inventory["Forecast Model"] == report["selected_model"]
    assert inventory["Average Daily Demand"] == round(
        report["future"]["Forecast"].iloc[:30].mean(), 2
    )

    app.radio[0].set_value(HISTORICAL_DEMAND)
    app.slider[0].set_value(3)
    app.slider[1].set_value(0.99)
    app.slider[2].set_value(14)
    app.run()
    historical = calculate_inventory_metrics(
        data.loc[(data["Product ID"] == "P0001") & (data["Store ID"] == "S001")],
        lead_time_days=3,
        service_level=0.99,
        target_coverage_days=14,
        demand_method=HISTORICAL_DEMAND,
    ).iloc[0]
    changed_row = app.dataframe[0].value.iloc[0]
    assert changed_row["Demand Estimation Method"] == HISTORICAL_DEMAND
    assert changed_row["Safety Stock"] == round(historical["Safety Stock"], 2)
    assert changed_row["Reorder Point"] == round(historical["Reorder Point"], 2)
    assert changed_row["Recommended Replenishment"] == historical[
        "Recommended Replenishment"
    ]

    app.multiselect[2].set_value(["Healthy inventory"])
    app.run()
    metrics = {metric.label: metric.value for metric in app.metric}
    assert metrics["Visible product-store pairs"] == "0"
    assert len(app.dataframe[0].value) == 0
    app.get("download_button")[0].click().run()
    assert not app.exception


def test_inventory_forecast_option_is_the_page_default() -> None:
    app = AppTest.from_file(
        str(PROJECT_ROOT / "pages" / "2_Inventory_Management.py"),
        default_timeout=180,
    )
    app.session_state["inventory_stores"] = ["S001"]
    app.session_state["inventory_products"] = ["P0001"]
    app.run()
    assert not app.exception
    assert app.radio[0].value == FORECASTED_DEMAND
