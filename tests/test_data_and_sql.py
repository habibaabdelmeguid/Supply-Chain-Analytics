import pandas as pd
import pytest

from src.data_processing import load_data
from src.sales_analysis import abc_classification, filter_sales_data, sales_summary


def test_loader_computes_revenue_and_preserves_provided_forecast(tmp_path) -> None:
    row = {
        "Date": "2024-01-01",
        "Store ID": "S001",
        "Product ID": "P0001",
        "Category": " Groceries ",
        "Region": "North",
        "Inventory Level": 12,
        "Units Sold": 4,
        "Units Ordered": 5,
        "Demand Forecast": -1,
        "Price": 2.5,
        "Discount": 0,
        "Weather Condition": "Sunny",
        "Holiday/Promotion": 0,
        "Competitor Pricing": 3,
        "Seasonality": "Winter",
    }
    path = tmp_path / "retail.csv"
    pd.DataFrame([row]).to_csv(path, index=False)

    result = load_data(path)

    assert result.loc[0, "Revenue"] == 10
    assert result.loc[0, "Category"] == "Groceries"
    assert result.loc[0, "Demand Forecast"] == -1


def test_loader_rejects_duplicate_product_store_date(tmp_path) -> None:
    row = {
        "Date": "2024-01-01",
        "Store ID": "S001",
        "Product ID": "P0001",
        "Category": "Groceries",
        "Region": "North",
        "Inventory Level": 12,
        "Units Sold": 4,
        "Units Ordered": 5,
        "Demand Forecast": 4,
        "Price": 2.5,
        "Discount": 0,
        "Weather Condition": "Sunny",
        "Holiday/Promotion": 0,
        "Competitor Pricing": 3,
        "Seasonality": "Winter",
    }
    path = tmp_path / "retail.csv"
    pd.DataFrame([row, row]).to_csv(path, index=False)

    with pytest.raises(ValueError, match="duplicate Date/Store ID/Product ID"):
        load_data(path)


def test_duckdb_sql_queries_calculate_summary_and_abc() -> None:
    data = pd.DataFrame(
        {
            "Date": pd.to_datetime(["2024-01-01", "2024-01-01", "2024-01-02"]),
            "Store ID": ["S001", "S001", "S002"],
            "Product ID": ["P0001", "P0002", "P0001"],
            "Category": ["A", "B", "A"],
            "Units Sold": [2, 1, 3],
            "Revenue": [20.0, 5.0, 30.0],
            "Holiday/Promotion": [0, 1, 0],
        }
    )

    assert sales_summary(data) == {
        "revenue": 55.0,
        "units_sold": 6,
        "products": 2,
        "stores": 2,
    }
    abc = abc_classification(data).set_index("product_id")
    assert abc.loc["P0001", "abc_class"] == "B"
    assert abc.loc["P0002", "abc_class"] == "C"


def test_sales_filters_apply_date_store_product_and_category() -> None:
    data = pd.DataFrame(
        {
            "Date": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03"]),
            "Store ID": ["S001", "S001", "S002"],
            "Product ID": ["P0001", "P0002", "P0001"],
            "Category": ["A", "A", "B"],
        }
    )

    filtered = filter_sales_data(
        data,
        start_date="2024-01-02",
        end_date="2024-01-03",
        store_id="S001",
        product_id="P0002",
        category="A",
    )

    assert filtered.index.tolist() == [1]
