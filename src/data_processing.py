from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data" / "retail_store_inventory.csv"
REQUIRED_COLUMNS = [
    "Date",
    "Store ID",
    "Product ID",
    "Category",
    "Region",
    "Inventory Level",
    "Units Sold",
    "Units Ordered",
    "Demand Forecast",
    "Price",
    "Discount",
    "Weather Condition",
    "Holiday/Promotion",
    "Competitor Pricing",
    "Seasonality",
]
NUMERIC_COLUMNS = [
    "Inventory Level",
    "Units Sold",
    "Units Ordered",
    "Demand Forecast",
    "Price",
    "Discount",
    "Holiday/Promotion",
    "Competitor Pricing",
]
KEY_COLUMNS = ["Date", "Store ID", "Product ID"]


def load_data(path: Path | str = DATA_PATH) -> pd.DataFrame:
    """Load and validate the daily retail dataset without changing the source CSV."""
    data = pd.read_csv(path)
    missing_columns = sorted(set(REQUIRED_COLUMNS) - set(data.columns))
    if missing_columns:
        raise ValueError(f"Dataset is missing required columns: {missing_columns}")

    data = data.loc[:, REQUIRED_COLUMNS].copy()
    for column in ["Store ID", "Product ID", "Category", "Region", "Weather Condition", "Seasonality"]:
        data[column] = data[column].astype("string").str.strip().replace("", pd.NA)
    data["Date"] = pd.to_datetime(data["Date"], errors="coerce")

    for column in NUMERIC_COLUMNS:
        data[column] = pd.to_numeric(data[column], errors="coerce")

    missing_rows = data.isna().any(axis=1)
    if missing_rows.any():
        raise ValueError(f"Dataset contains {missing_rows.sum()} rows with missing required values.")
    if data.duplicated(KEY_COLUMNS).any():
        raise ValueError("Dataset contains duplicate Date/Store ID/Product ID records.")

    finite_numeric = np.isfinite(data[NUMERIC_COLUMNS].to_numpy(dtype=float)).all(axis=1)
    invalid = (
        ~finite_numeric
        | (data["Units Sold"] < 0)
        | (data["Inventory Level"] < 0)
        | (data["Units Ordered"] < 0)
        | (data["Price"] <= 0)
        | (data["Discount"] < 0)
        | (data["Discount"] > 100)
        | (data["Competitor Pricing"] < 0)
        | ~data["Holiday/Promotion"].isin([0, 1])
    )
    if invalid.any():
        raise ValueError(f"Dataset contains {invalid.sum()} records with invalid sales/inventory values.")

    data["Revenue"] = data["Units Sold"] * data["Price"]
    data["Units Sold"] = data["Units Sold"].astype("int64")
    data["Inventory Level"] = data["Inventory Level"].astype("int64")
    data["Units Ordered"] = data["Units Ordered"].astype("int64")
    data["Holiday/Promotion"] = data["Holiday/Promotion"].astype("int64")
    return data.sort_values(KEY_COLUMNS).reset_index(drop=True)


def quality_summary(data: pd.DataFrame) -> dict[str, int | str]:
    """Return compact data-quality facts for display and documentation."""
    category_counts = data.groupby("Product ID")["Category"].nunique()
    pair_category_counts = data.groupby(["Product ID", "Store ID"])["Category"].nunique()
    return {
        "rows": len(data),
        "missing_values": int(data.isna().sum().sum()),
        "duplicate_keys": int(data.duplicated(KEY_COLUMNS).sum()),
        "negative_provided_forecasts": int((data["Demand Forecast"] < 0).sum()),
        "products_with_multiple_categories": int((category_counts > 1).sum()),
        "product_store_pairs_with_multiple_categories": int((pair_category_counts > 1).sum()),
        "observations_for_products_with_multiple_categories": int(
            data["Product ID"].isin(category_counts[category_counts > 1].index).sum()
        ),
        "start_date": data["Date"].min().strftime("%Y-%m-%d"),
        "end_date": data["Date"].max().strftime("%Y-%m-%d"),
        "products": int(data["Product ID"].nunique()),
        "stores": int(data["Store ID"].nunique()),
    }


def daily_product_store_series(data: pd.DataFrame, product_id: str, store_id: str) -> pd.Series:
    """Return a complete daily units-sold series, filling missing dates with zero."""
    selected = data.loc[
        (data["Product ID"] == product_id) & (data["Store ID"] == store_id),
        ["Date", "Units Sold"],
    ]
    if selected.empty:
        raise ValueError(f"No records found for product {product_id} at store {store_id}.")
    daily = selected.groupby("Date")["Units Sold"].sum().sort_index()
    full_dates = pd.date_range(daily.index.min(), daily.index.max(), freq="D")
    return daily.reindex(full_dates, fill_value=0).astype(float).rename("Units Sold")
