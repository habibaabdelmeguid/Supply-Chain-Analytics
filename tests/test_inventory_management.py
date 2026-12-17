import math
from math import ceil
from statistics import NormalDist

import pandas as pd
import pytest

from src.inventory_management import (
    FORECASTED_DEMAND,
    HISTORICAL_DEMAND,
    calculate_inventory_metrics,
)


def _inventory_data(units: list[int], inventory: int) -> pd.DataFrame:
    dates = pd.date_range("2024-01-01", periods=len(units), freq="D")
    return pd.DataFrame(
        {
            "Date": dates,
            "Store ID": ["S001"] * len(units),
            "Product ID": ["P0001"] * len(units),
            "Category": ["Groceries"] * len(units),
            "Units Sold": units,
            "Inventory Level": [inventory] * len(units),
        }
    )


def test_inventory_formulas_and_latest_snapshot() -> None:
    data = _inventory_data([5, 15, 5, 15], inventory=20)
    data.loc[data.index[-1], "Inventory Level"] = 20

    result = calculate_inventory_metrics(
        data, lead_time_days=4, service_level=0.95, target_coverage_days=30
    ).iloc[0]
    demand_std = pd.Series([5, 15, 5, 15], dtype=float).std(ddof=1)
    expected_safety_stock = NormalDist().inv_cdf(0.95) * demand_std * math.sqrt(4)

    assert result["Current Inventory"] == 20
    assert result["Average Daily Demand"] == 10
    assert result["Safety Stock"] == pytest.approx(expected_safety_stock)
    assert result["Reorder Point"] == pytest.approx(40 + expected_safety_stock)
    assert result["Recommended Replenishment"] == ceil(300 + expected_safety_stock - 20)
    assert result["Inventory Status"] == "Replenishment required"


def test_zero_demand_does_not_create_false_runout_or_order() -> None:
    result = calculate_inventory_metrics(_inventory_data([0, 0, 0], inventory=5)).iloc[0]

    assert math.isnan(result["Days of Inventory"])
    assert result["Recommended Replenishment"] == 0
    assert not result["Run-out Before Lead Time"]
    assert result["Inventory Status"] == "Potential overstock"


def test_inventory_assumptions_are_validated() -> None:
    data = _inventory_data([1, 2], inventory=10)

    with pytest.raises(ValueError, match="Lead time"):
        calculate_inventory_metrics(data, lead_time_days=0)


def test_recommendations_update_when_inventory_assumptions_change() -> None:
    data = _inventory_data([5, 15, 5, 15], inventory=20)
    baseline = calculate_inventory_metrics(
        data, lead_time_days=4, service_level=0.90, target_coverage_days=14
    ).iloc[0]
    adjusted = calculate_inventory_metrics(
        data, lead_time_days=8, service_level=0.99, target_coverage_days=30
    ).iloc[0]

    assert adjusted["Safety Stock"] > baseline["Safety Stock"]
    assert adjusted["Reorder Point"] > baseline["Reorder Point"]
    assert adjusted["Recommended Replenishment"] > baseline["Recommended Replenishment"]


def _forecast_data(values: list[float], start: str = "2024-01-05") -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Product ID": ["P0001"] * len(values),
            "Store ID": ["S001"] * len(values),
            "Date": pd.date_range(start, periods=len(values), freq="D"),
            "Forecast": values,
            "Model": ["Moving Average"] * len(values),
        }
    )


def test_forecast_demand_drives_lead_time_target_and_replenishment() -> None:
    data = _inventory_data([5, 15, 5, 15], inventory=20)
    forecast = _forecast_data([2, 3, 4, 5, 6])

    result = calculate_inventory_metrics(
        data,
        lead_time_days=2,
        service_level=0.95,
        target_coverage_days=4,
        demand_method=FORECASTED_DEMAND,
        forecasts=forecast,
    ).iloc[0]
    demand_std = pd.Series([5, 15, 5, 15], dtype=float).std(ddof=1)
    expected_safety_stock = NormalDist().inv_cdf(0.95) * demand_std * math.sqrt(2)

    assert result["Demand Estimation Method"] == FORECASTED_DEMAND
    assert result["Forecast Model"] == "Moving Average"
    assert result["Average Daily Demand"] == 3.5
    assert result["Expected Demand During Lead Time"] == 5
    assert result["Expected Demand During Target Coverage"] == 14
    assert result["Safety Stock"] == pytest.approx(expected_safety_stock)
    assert result["Reorder Point"] == pytest.approx(5 + expected_safety_stock)
    assert result["Days of Inventory"] == pytest.approx(20 / 3.5)
    assert result["Recommended Replenishment"] == ceil(14 + expected_safety_stock - 20)
    assert not result["Run-out Before Lead Time"]


def test_historical_mode_uses_recent_sales_average() -> None:
    data = _inventory_data([5, 15, 5, 15], inventory=20)
    result = calculate_inventory_metrics(
        data,
        lead_time_days=2,
        service_level=0.90,
        target_coverage_days=4,
        demand_method=HISTORICAL_DEMAND,
    ).iloc[0]

    assert result["Demand Estimation Method"] == HISTORICAL_DEMAND
    assert result["Average Daily Demand"] == 10
    assert result["Expected Demand During Lead Time"] == 20
    assert result["Expected Demand During Target Coverage"] == 40


def test_forecast_horizon_must_cover_lead_and_target_days() -> None:
    data = _inventory_data([5, 15, 5, 15], inventory=20)

    with pytest.raises(ValueError, match="3 are required"):
        calculate_inventory_metrics(
            data,
            lead_time_days=2,
            target_coverage_days=3,
            demand_method=FORECASTED_DEMAND,
            forecasts=_forecast_data([2, 3]),
        )


def test_forecasts_must_be_contiguous_and_follow_latest_snapshot() -> None:
    data = _inventory_data([5, 15, 5, 15], inventory=20)
    forecast = _forecast_data([2, 3, 4, 5])
    forecast.loc[1:, "Date"] = forecast.loc[1:, "Date"] + pd.Timedelta(1, unit="D")

    with pytest.raises(ValueError, match="consecutive days immediately after"):
        calculate_inventory_metrics(
            data,
            lead_time_days=2,
            target_coverage_days=3,
            demand_method=FORECASTED_DEMAND,
            forecasts=forecast,
        )
