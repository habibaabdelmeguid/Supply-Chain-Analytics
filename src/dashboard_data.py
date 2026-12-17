import pandas as pd
import streamlit as st

from src.data_processing import DATA_PATH, load_data
from src.forecasting import forecast_report


@st.cache_data(show_spinner="Loading and validating the dataset...")
def _load_data(path: str, modified_ns: int, file_size: int) -> pd.DataFrame:
    return load_data(path)


def get_data() -> pd.DataFrame:
    stat = DATA_PATH.stat()
    return _load_data(str(DATA_PATH), stat.st_mtime_ns, stat.st_size)


@st.cache_data(show_spinner="Evaluating demand forecasts...")
def get_forecast_report(series: pd.Series, horizon: int = 30) -> dict[str, object]:
    return forecast_report(series, horizon=horizon)


@st.cache_data(show_spinner="Forecasting selected product-store demand...")
def get_product_store_forecasts(data: pd.DataFrame, horizon: int) -> pd.DataFrame:
    if horizon < 1:
        raise ValueError("Forecast horizon must be at least one day.")
    from src.data_processing import daily_product_store_series

    frames = []
    pairs = data[["Product ID", "Store ID"]].drop_duplicates().sort_values(
        ["Product ID", "Store ID"]
    )
    for row in pairs.itertuples(index=False):
        series = daily_product_store_series(data, row[0], row[1])
        report = get_forecast_report(series, horizon)
        future = report["future"].copy()
        future["Product ID"] = row[0]
        future["Store ID"] = row[1]
        frames.append(future)
    if not frames:
        raise ValueError("No product-store demand series are available to forecast.")
    return pd.concat(frames, ignore_index=True)
