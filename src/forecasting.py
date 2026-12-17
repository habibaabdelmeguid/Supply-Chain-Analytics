from collections.abc import Sequence

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing


MOVING_AVERAGE = "Moving Average"
HOLT_WINTERS = "Holt-Winters"
MODELS = [MOVING_AVERAGE, HOLT_WINTERS]
MIN_EVALUATION_HISTORY = 90
HOLDOUT_DAYS = 30
MAX_FORECAST_HORIZON_DAYS = 90


def evaluate_metrics(actual: Sequence[float], predicted: Sequence[float]) -> dict[str, float | None]:
    actual_array = np.asarray(actual, dtype=float)
    predicted_array = np.asarray(predicted, dtype=float)
    if actual_array.ndim != 1 or predicted_array.ndim != 1:
        raise ValueError("Actual and predicted values must be one-dimensional.")
    if len(actual_array) != len(predicted_array):
        raise ValueError("Actual and predicted values must have the same length.")
    if len(actual_array) == 0:
        raise ValueError("At least one actual/predicted pair is required.")
    if not np.isfinite(actual_array).all() or not np.isfinite(predicted_array).all():
        raise ValueError("Actual and predicted values must be finite.")

    errors = np.abs(actual_array - predicted_array)
    denominator = np.abs(actual_array).sum()
    wape = float(errors.sum() / denominator * 100) if denominator > 0 else None
    return {"MAE": float(errors.mean()), "WAPE": wape}


def moving_average_forecast(history: Sequence[float], horizon: int, window: int = 7) -> np.ndarray:
    values = np.asarray(history, dtype=float)
    if horizon < 1:
        raise ValueError("Forecast horizon must be at least one day.")
    if len(values) == 0 or not np.isfinite(values).all():
        raise ValueError("Moving Average requires finite historical observations.")
    average = max(0.0, float(values[-window:].mean()))
    return np.full(horizon, average, dtype=float)


def holt_winters_forecast(history: Sequence[float], horizon: int) -> np.ndarray:
    values = np.asarray(history, dtype=float)
    if horizon < 1:
        raise ValueError("Forecast horizon must be at least one day.")
    if len(values) < 28:
        raise ValueError("Holt-Winters requires at least 28 daily observations.")
    if not np.isfinite(values).all():
        raise ValueError("Holt-Winters requires finite historical observations.")
    if np.allclose(values, values[0]):
        return np.full(horizon, max(float(values[0]), 0.0), dtype=float)
    fit = ExponentialSmoothing(
        values,
        trend="add",
        damped_trend=True,
        seasonal="add",
        seasonal_periods=7,
        initialization_method="estimated",
    ).fit(optimized=True)
    return np.maximum(np.asarray(fit.forecast(horizon), dtype=float), 0.0)


def _predict(model: str, history: Sequence[float], horizon: int) -> np.ndarray:
    if model == MOVING_AVERAGE:
        return moving_average_forecast(history, horizon)
    if model == HOLT_WINTERS:
        return holt_winters_forecast(history, horizon)
    raise ValueError(f"Unsupported forecasting model: {model}")


def forecast_report(series: pd.Series, horizon: int = 30) -> dict[str, object]:
    """Select by a chronological validation window and score once on a later test window."""
    if not isinstance(series.index, pd.DatetimeIndex):
        raise ValueError("Demand history must use a DatetimeIndex.")
    if not series.index.is_monotonic_increasing or series.index.has_duplicates:
        raise ValueError("Demand history dates must be unique and chronological.")
    expected_dates = pd.date_range(series.index[0], series.index[-1], freq="D")
    if not series.index.equals(expected_dates):
        raise ValueError("Demand history must contain one continuous daily observation per date.")
    values = series.astype(float).to_numpy()
    if horizon < 1:
        raise ValueError("Forecast horizon must be at least one day.")
    if len(values) == 0 or not np.isfinite(values).all() or (values < 0).any():
        raise ValueError("Demand history must contain finite, non-negative values.")

    enough_history = len(values) >= MIN_EVALUATION_HISTORY
    validation_scores: dict[str, dict[str, float | None]] = {}
    test_scores: dict[str, dict[str, float | None]] = {}
    test_predictions = pd.DataFrame()
    selected_model = MOVING_AVERAGE
    reason = None

    if enough_history:
        test_start = len(values) - HOLDOUT_DAYS
        validation_start = test_start - HOLDOUT_DAYS
        validation_actual = values[validation_start:test_start]
        validation_history = values[:validation_start]
        for model in MODELS:
            validation_prediction = _predict(model, validation_history, HOLDOUT_DAYS)
            validation_scores[model] = evaluate_metrics(validation_actual, validation_prediction)

        def rank(model: str) -> tuple[float, float]:
            score = validation_scores[model]
            return (score["WAPE"] if score["WAPE"] is not None else float("inf"), score["MAE"])

        selected_model = min(MODELS, key=rank)
        test_actual = values[test_start:]
        test_history = values[:test_start]
        test_predictions = pd.DataFrame(
            {
                "Date": series.index[test_start:],
                "Actual": test_actual,
                **{model: _predict(model, test_history, HOLDOUT_DAYS) for model in MODELS},
            }
        )
        test_scores = {
            model: evaluate_metrics(test_actual, test_predictions[model].to_numpy())
            for model in MODELS
        }
    else:
        reason = (
            f"At least {MIN_EVALUATION_HISTORY} daily observations are needed for two "
            "30-day holdouts and a minimum training history; using Moving Average without "
            "claiming a validated winner."
        )

    future_values = _predict(selected_model, values, horizon)
    future_dates = pd.date_range(
        series.index[-1] + pd.Timedelta(1, unit="D"), periods=horizon, freq="D"
    )
    future = pd.DataFrame(
        {"Date": future_dates, "Forecast": future_values, "Model": selected_model}
    )
    return {
        "selected_model": selected_model,
        "validation_scores": validation_scores,
        "test_scores": test_scores,
        "test_predictions": test_predictions,
        "future": future,
        "reason": reason,
        "validation_days": HOLDOUT_DAYS if enough_history else 0,
        "test_days": HOLDOUT_DAYS if enough_history else 0,
    }


