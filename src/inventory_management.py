from math import ceil
from statistics import NormalDist

import numpy as np
import pandas as pd


HISTORICAL_DEMAND = "Historical demand"
FORECASTED_DEMAND = "Forecasted demand"
DEMAND_METHODS = [FORECASTED_DEMAND, HISTORICAL_DEMAND]


def calculate_inventory_metrics(
    data: pd.DataFrame,
    lead_time_days: int = 7,
    service_level: float = 0.95,
    target_coverage_days: int = 30,
    demand_method: str = HISTORICAL_DEMAND,
    forecasts: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Create one replenishment recommendation per product/store pair."""
    if lead_time_days < 1:
        raise ValueError("Lead time must be at least one day.")
    if not 0.5 <= service_level <= 0.999:
        raise ValueError("Service level must be between 0.50 and 0.999.")
    if target_coverage_days < 1:
        raise ValueError("Target coverage must be at least one day.")
    if demand_method not in DEMAND_METHODS:
        raise ValueError(f"Demand method must be one of {DEMAND_METHODS}.")
    if data.empty:
        raise ValueError("Inventory calculations require at least one data row.")

    z_score = NormalDist().inv_cdf(service_level)
    forecast_groups: dict[tuple[str, str], pd.DataFrame] = {}
    target_days = max(target_coverage_days, lead_time_days)
    required_forecast_days = max(lead_time_days, target_days)
    if demand_method == FORECASTED_DEMAND:
        if forecasts is None:
            raise ValueError("Forecasted demand requires product-store forecasts.")
        required_columns = {"Product ID", "Store ID", "Date", "Forecast"}
        missing_columns = required_columns - set(forecasts.columns)
        if missing_columns:
            raise ValueError(f"Forecast table is missing columns: {sorted(missing_columns)}")
        forecast_table = forecasts.copy()
        forecast_table["Date"] = pd.to_datetime(forecast_table["Date"], errors="coerce")
        forecast_table["Forecast"] = pd.to_numeric(forecast_table["Forecast"], errors="coerce")
        if forecast_table[["Date", "Forecast"]].isna().any().any():
            raise ValueError("Forecast dates and values must not be missing.")
        if (
            not np.isfinite(forecast_table["Forecast"].to_numpy(dtype=float)).all()
            or (forecast_table["Forecast"] < 0).any()
        ):
            raise ValueError("Forecast values must be finite and non-negative.")
        if forecast_table.duplicated(["Product ID", "Store ID", "Date"]).any():
            raise ValueError("Forecast table contains duplicate product-store dates.")
        for key, group in forecast_table.groupby(["Product ID", "Store ID"], sort=False):
            forecast_groups[key] = group.sort_values("Date").reset_index(drop=True)

    latest = (
        data.sort_values("Date")
        .drop_duplicates(["Product ID", "Store ID"], keep="last")
        .set_index(["Product ID", "Store ID"])
    )
    records: list[dict[str, object]] = []
    for (product_id, store_id), group in data.groupby(["Product ID", "Store ID"], sort=True):
        daily = group.groupby("Date")["Units Sold"].sum().sort_index().astype(float)
        complete_dates = pd.date_range(daily.index.min(), daily.index.max(), freq="D")
        daily = daily.reindex(complete_dates, fill_value=0).tail(90)
        demand_std = float(daily.std(ddof=1)) if len(daily) > 1 else 0.0
        safety_stock = z_score * demand_std * np.sqrt(lead_time_days)
        current_inventory = float(latest.loc[(product_id, store_id), "Inventory Level"])
        forecast_model: str | None = None
        if demand_method == FORECASTED_DEMAND:
            key = (product_id, store_id)
            future = forecast_groups.get(key)
            next_date = pd.Timestamp(latest.loc[key, "Date"]) + pd.Timedelta(1, unit="D")
            expected_dates = pd.date_range(next_date, periods=required_forecast_days, freq="D")
            if future is None or len(future) < required_forecast_days:
                available = 0 if future is None else len(future)
                raise ValueError(
                    f"{product_id}/{store_id} has {available} forecast days; "
                    f"{required_forecast_days} are required for lead time and coverage."
                )
            window = future.iloc[:required_forecast_days]
            if not pd.DatetimeIndex(window["Date"]).equals(expected_dates):
                raise ValueError(
                    f"{product_id}/{store_id} forecasts must cover the required consecutive "
                    "days immediately after its latest inventory observation."
                )
            forecast_values = window["Forecast"].to_numpy(dtype=float)
            lead_time_demand = float(forecast_values[:lead_time_days].sum())
            target_period_demand = float(forecast_values[:target_days].sum())
            average_daily_demand = float(forecast_values[:target_days].mean())
            forecast_model = (
                str(window["Model"].iloc[0]) if "Model" in window.columns else None
            )
        else:
            average_daily_demand = float(daily.tail(30).mean()) if not daily.empty else 0.0
            lead_time_demand = average_daily_demand * lead_time_days
            target_period_demand = average_daily_demand * target_days

        reorder_point = lead_time_demand + safety_stock
        target_stock = target_period_demand + safety_stock
        days_inventory = (
            current_inventory / average_daily_demand if average_daily_demand > 0 else np.nan
        )
        replenishment_quantity = max(0, ceil(target_stock - current_inventory))
        stockout_risk = lead_time_demand > current_inventory

        if average_daily_demand > 0 and current_inventory <= reorder_point:
            status = "Replenishment required"
        elif current_inventory > target_stock:
            status = "Potential overstock"
        else:
            status = "Healthy inventory"

        latest_row = latest.loc[(product_id, store_id)]
        records.append(
            {
                "Product ID": product_id,
                "Store ID": store_id,
                "Recorded Category (latest row)": latest_row["Category"],
                "As of": latest_row["Date"],
                "Demand Estimation Method": demand_method,
                "Forecast Model": forecast_model,
                "Current Inventory": current_inventory,
                "Average Daily Demand": average_daily_demand,
                "Daily Demand Std Dev": demand_std,
                "Safety Stock": safety_stock,
                "Expected Demand During Lead Time": lead_time_demand,
                "Reorder Point": reorder_point,
                "Days of Inventory": days_inventory,
                "Expected Demand During Target Coverage": target_period_demand,
                "Target Stock": target_stock,
                "Recommended Replenishment": replenishment_quantity,
                "Inventory Status": status,
                "Run-out Before Lead Time": stockout_risk,
            }
        )
    return pd.DataFrame(records)
