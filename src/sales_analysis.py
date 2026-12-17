from datetime import date, datetime
from pathlib import Path

import duckdb
import pandas as pd


SQL_PATH = Path(__file__).resolve().parents[1] / "sql" / "analysis_queries.sql"


def filter_sales_data(
    data: pd.DataFrame,
    start_date: date | datetime | None = None,
    end_date: date | datetime | None = None,
    store_id: str | None = None,
    product_id: str | None = None,
    category: str | None = None,
) -> pd.DataFrame:
    filtered = data
    if start_date is not None:
        filtered = filtered.loc[filtered["Date"] >= pd.Timestamp(start_date)]
    if end_date is not None:
        filtered = filtered.loc[filtered["Date"] <= pd.Timestamp(end_date)]
    if store_id is not None:
        filtered = filtered.loc[filtered["Store ID"] == store_id]
    if product_id is not None:
        filtered = filtered.loc[filtered["Product ID"] == product_id]
    if category is not None:
        filtered = filtered.loc[filtered["Category"] == category]
    return filtered.copy()


def _queries() -> dict[str, str]:
    text = SQL_PATH.read_text(encoding="utf-8")
    queries: dict[str, list[str]] = {}
    current_name: str | None = None
    for line in text.splitlines():
        if line.startswith("-- QUERY: "):
            current_name = line.removeprefix("-- QUERY: ").strip()
            queries[current_name] = []
        elif current_name is not None:
            queries[current_name].append(line)
    return {name: "\n".join(lines).strip() for name, lines in queries.items()}


def run_analysis(data: pd.DataFrame, query_name: str) -> pd.DataFrame:
    """Run a named query from the project's SQL file against the filtered sales frame."""
    query = _queries().get(query_name)
    if not query:
        raise KeyError(f"Unknown SQL query: {query_name}")
    with duckdb.connect(database=":memory:") as connection:
        connection.register("sales", data)
        return connection.execute(query).fetchdf()


def sales_summary(data: pd.DataFrame) -> dict[str, float | int]:
    result = run_analysis(data, "overview").iloc[0]
    return {
        "revenue": float(result["total_revenue"]),
        "units_sold": int(result["total_units_sold"]),
        "products": int(result["product_count"]),
        "stores": int(result["store_count"]),
    }


def monthly_sales(data: pd.DataFrame) -> pd.DataFrame:
    return run_analysis(data, "monthly_sales")


def daily_sales(data: pd.DataFrame) -> pd.DataFrame:
    return run_analysis(data, "daily_sales")


def sales_by_category(data: pd.DataFrame) -> pd.DataFrame:
    return run_analysis(data, "sales_by_category")


def sales_by_store(data: pd.DataFrame) -> pd.DataFrame:
    return run_analysis(data, "sales_by_store")


def top_products(data: pd.DataFrame, limit: int = 10) -> pd.DataFrame:
    result = run_analysis(data, "top_products")
    return result.head(limit)


def slow_products(data: pd.DataFrame, limit: int = 10) -> pd.DataFrame:
    return run_analysis(data, "slow_products").head(limit)


def seasonality(data: pd.DataFrame) -> pd.DataFrame:
    return run_analysis(data, "seasonality")


def promotion_comparison(data: pd.DataFrame) -> pd.DataFrame:
    return run_analysis(data, "promotion_comparison")


def abc_classification(data: pd.DataFrame) -> pd.DataFrame:
    return run_analysis(data, "abc_classification")
