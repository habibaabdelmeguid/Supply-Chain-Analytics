import numpy as np
import pandas as pd
import pytest

from src.forecasting import evaluate_metrics, forecast_report


def test_evaluate_metrics_uses_weighted_absolute_percentage_error() -> None:
    metrics = evaluate_metrics([10, 0], [8, 2])

    assert metrics["MAE"] == 2
    assert metrics["WAPE"] == 40


def test_wape_is_undefined_when_actual_demand_is_zero() -> None:
    metrics = evaluate_metrics([0, 0], [1, 2])

    assert metrics == {"MAE": 1.5, "WAPE": None}


def test_forecast_report_does_not_use_test_observations_for_test_predictions() -> None:
    index = pd.date_range("2022-01-01", periods=120, freq="D")
    values = np.asarray([10 + (day % 7) * 2 for day in range(120)], dtype=float)
    original = forecast_report(pd.Series(values, index=index))

    changed_test_values = values.copy()
    changed_test_values[-30:] = 400
    changed = forecast_report(pd.Series(changed_test_values, index=index))

    assert original["selected_model"] == changed["selected_model"]
    assert original["validation_scores"] == changed["validation_scores"]
    pd.testing.assert_frame_equal(
        original["test_predictions"].drop(columns="Actual"),
        changed["test_predictions"].drop(columns="Actual"),
    )


def test_short_history_uses_moving_average_without_validated_scores() -> None:
    series = pd.Series([1, 2, 3], index=pd.date_range("2024-01-01", periods=3))

    report = forecast_report(series, horizon=5)

    assert report["selected_model"] == "Moving Average"
    assert report["validation_scores"] == {}
    assert len(report["future"]) == 5
    assert report["reason"]


def test_zero_demand_produces_nonnegative_forecasts_and_undefined_wape() -> None:
    series = pd.Series([0.0] * 100, index=pd.date_range("2024-01-01", periods=100))

    report = forecast_report(series)

    assert all(report["future"]["Forecast"] >= 0)
    assert report["test_scores"][report["selected_model"]]["WAPE"] is None


def test_metrics_reject_mismatched_series() -> None:
    with pytest.raises(ValueError, match="same length"):
        evaluate_metrics([1, 2], [1])
