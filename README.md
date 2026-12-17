# Supply Chain Analytics & Demand Forecasting

A portfolio project for data analytics, business intelligence, advanced analytics, and supply
chain roles. It combines SQL-based sales analysis, demand forecasting, and transparent
replenishment rules in a practical retail decision-support dashboard. It answers:

1. **What happened?** Explore historical sales and inventory.
2. **What may happen next?** Compare simple 30-day demand forecasts.
3. **What should we do?** Review transparent, assumption-based replenishment recommendations.

The project favors understandable calculations over advanced optimization. All business metrics are calculated from the supplied data; forecast output is never hardcoded.

## Business problem and objectives

Retail planners need a consistent way to understand sales patterns, estimate near-term demand, and identify product-store pairs that may need replenishment. This project demonstrates an end-to-end analytical workflow that:

- Validates and prepares daily retail records for analysis.
- Summarizes sales performance with SQL-backed KPIs and product classification.
- Compares simple forecasting methods using chronological validation and a separate holdout period.
- Converts demand estimates and explicit planning assumptions into interpretable inventory indicators and replenishment quantities.
- Makes the calculations, assumptions, and data limitations visible in an interactive dashboard.

## Dataset and data quality

The project uses the Kaggle [Retail Store Inventory Forecasting Dataset](https://www.kaggle.com/datasets/anirudhchauhan/retail-store-inventory-forecasting-dataset), described by its author as synthetic. The Kaggle listing reports a **CC0: Public Domain** license. The original `data/retail_store_inventory.csv` is preserved unchanged. Recheck the dataset listing and license before redistributing the CSV in another public repository.

The inspected file has **73,100 rows**, daily records from **2022-01-01 to 2024-01-01**, **20 product IDs** (`P0001`–`P0020`), and **5 store IDs** (`S001`–`S005`) with 100 product-store observations each day. Recorded categories are Clothing, Electronics, Furniture, Groceries, and Toys. The dataset has no missing fields or duplicate date/store/product keys. Sales, inventory, and prices are non-negative/positive; the supplied `Demand Forecast` field has **673 negative values**.

`src/data_processing.py` parses and validates the input, trims descriptors, checks composite-key uniqueness and business-value constraints, converts numeric fields, and derives `Revenue = Units Sold × Price`. It does not impute required sales or inventory values: incomplete or invalid records raise a clear error for review. The supplied forecast is retained for data-quality context but is never passed into a forecasting model.

| Dataset columns | Loaded type |
| --- | --- |
| `Date` | `datetime64[ns]` |
| `Store ID`, `Product ID`, `Category`, `Region`, `Weather Condition`, `Seasonality` | string |
| `Inventory Level`, `Units Sold`, `Units Ordered`, `Holiday/Promotion` | integer |
| `Demand Forecast`, `Price`, `Discount`, `Competitor Pricing` | numeric (float) |
| Derived `Revenue` | numeric (float; units × price) |

### Variable interpretation and limitations

- **Units Sold** is used as a proxy for customer demand; it is not observed unconstrained demand and may not reflect lost sales or stockouts.
- **Inventory Level** is treated as an on-hand snapshot. The latest row per product/store is used; inventory snapshots are never summed over time.
- **Units Ordered** is included in the source but does not establish reliable outstanding purchase orders or backorders.
- **Price** is multiplied by units sold to estimate sales value; the source does not establish whether Price is pre- or post-discount, so Discount is not applied. No currency is specified; returns, tax, and accounting adjustments are not represented.
- All **20 of 20 Product IDs** appear under all five categories across rows, and all **100 of 100 product-store pairs** do too. This affects all 73,100 observations. The Sales page labels the category filter as a recorded row attribute and warns that product/category ownership is not reliable. Category totals and category-filtered ABC are descriptive of row labels, not verified product assortment. The inventory table shows only the latest row's recorded category label.
- **Seasonality** varies by row even for the same product and is not used as a model input or treated as a reliable calendar season label.
- **Holiday/Promotion** is a binary flag. The file does not establish causal uplift; this dashboard compares recorded promotional and non-promotional observations only.
- Weather, competitor pricing, discounts, region, and the supplied `Demand Forecast` are not forecast model inputs. In particular, future values of these fields could create leakage.

Synthetic data can validate software workflows, but it does not demonstrate real-world forecast performance or confirm actual stockouts.

## Technologies used

Python, Pandas, NumPy, DuckDB SQL, Statsmodels, Streamlit, Plotly, and Pytest. DuckDB runs in-memory over the already-loaded CSV; no database server, paid API, or external service is required.

The dashboard frontend is implemented in Streamlit; there is no separate JavaScript frontend or frontend package manifest.

## Data analysis methodology

1. Load and validate the supplied CSV, enforce required data-quality constraints, and derive estimated sales value as `Units Sold × Price`.
2. Apply dashboard filters and use DuckDB SQL for sales summaries, comparisons, trends, and ABC classification.
3. Build a complete daily `Units Sold` series for each product-store pair; compare the seven-day Moving Average and weekly Holt-Winters with chronological validation and a later test window.
4. Calculate inventory indicators from the selected forecast or recent history, using adjustable lead-time, service-level, and coverage assumptions.

## Project structure

```text
.
├── app.py                         # Sales analysis dashboard
├── pages/
│   ├── 1_Demand_Forecasting.py    # Forecast comparison and download
│   └── 2_Inventory_Management.py  # Inventory metrics and recommendations
├── src/
│   ├── data_processing.py         # Loading, validation, and daily series
│   ├── dashboard_data.py          # Cached dashboard data and forecasts
│   ├── sales_analysis.py          # SQL-backed analysis functions
│   ├── forecasting.py             # Forecast models and evaluation
│   └── inventory_management.py    # Replenishment calculations
├── sql/
│   └── analysis_queries.sql       # Dashboard analysis queries
├── data/
│   └── retail_store_inventory.csv # Synthetic sample dataset
├── tests/                          # Analytics and Streamlit tests
├── requirements.txt
├── .env.example
└── README.md
```

`Project_Improvement_Report.pdf` is also present at the project root as a supplementary document.

## Business insights and KPIs

`sql/analysis_queries.sql` contains the SQL used by the app: filtered KPIs, daily/monthly aggregation, category and store comparisons, best/slow-moving products, calendar-month patterns, promotion comparisons with `CASE WHEN`, and ABC classification using CTEs and window functions. Filters on the Sales Analysis page are applied before the DuckDB queries run.

Revenue and units are calculated from the complete dataset. The dataset contains **9,975,582 units sold** and estimated sales value of **550,228,884.91 dataset price units**; no currency is specified in the source. Average daily units range from about **13,403 to 13,944** across calendar months, a modest spread in this synthetic sample. Promotion and non-promotion average units per record are nearly identical (**136.42 vs 136.51**); this is descriptive only and does not establish promotion effectiveness.

ABC classes use each product's share of estimated sales value on the filtered data: A through 80% cumulative revenue, B through 95%, and C thereafter. At the full-dataset level, the result is 15 A, 3 B, and 2 C products; because product revenue values are fairly even, this is a cumulative threshold outcome rather than evidence of a highly concentrated real portfolio.

## Demand forecasting

Forecasting is performed independently for each selected product/store pair using daily `Units Sold`, with missing calendar dates filled as zero. Forecast horizon is 30 days.

- **Moving Average:** repeats the average of the latest seven observed days.
- **Holt-Winters:** additive trend with damped trend and additive weekly seasonality (7-day period); negative outputs are clipped to zero.

For series with at least 90 daily observations, the latest 30 days are the test period; the 30 days immediately before that are validation, and all earlier observations are training. Each candidate is forecast from data available before its evaluation window. The validation WAPE selects the model (MAE breaks a tie/zero-demand case); the selected model is then reported on the later, unseen test window. The final 30-day forecast is fitted using observations through the latest date. Series shorter than 90 days use Moving Average without a performance claim. WAPE is undefined when total actual test demand is zero.

### Observed evaluation results

For the example series **P0001 at S001** (731 observations; 671 training days, 30 validation days, 30 test days), validation selected Holt-Winters:

| Model | Validation MAE | Validation WAPE | Unseen test MAE | Unseen test WAPE |
| --- | ---: | ---: | ---: | ---: |
| Moving Average | 103.56 | 71.23% | 75.08 | 59.67% |
| Holt-Winters (selected) | 93.37 | 64.21% | 71.17 | 56.56% |

Across the 100 product-store pairs, validation selected Holt-Winters for 50 and Moving Average for 50. The selected model's mean unseen-test WAPE is about **67.17%** (median **64.41%**). Across all pairs, the pooled-record Units Sold standard deviation is about **108.9** against a mean of **136.5** (approximately **80% coefficient of variation**). Month-level total average daily units range only about 4% from the lowest to highest month; noisy day-to-day series and modest aggregate month effects help explain why two simple univariate methods retain large errors. For P0001/S001, the future forecast averages about **138 units per day** over its next 30 days. The high test errors are not an accuracy claim; the forecast demonstrates chronological evaluation, and it is not production-ready.

Unusually high accuracy should be treated cautiously: this is synthetic data, sales may not equal unconstrained demand, and the supplied forecast field is deliberately excluded. The dashboard shows both validation and test scores to make model selection and out-of-sample performance visible.

## Inventory calculations

Default assumptions are **7 lead-time days**, **95% service level**, and **30 target coverage days**; all are adjustable on the Inventory Management page. They are planning inputs, not dataset facts. The page defaults to **Forecasted demand**, using the model selected by validation for each product-store series. A radio option switches to **Historical demand**, which uses the most recent 30 calendar days of sales.

- Average daily demand: mean of daily forecasts over the effective target coverage window in forecast mode, or mean of the latest 30 daily `Units Sold` observations in historical mode.
- Daily demand standard deviation: sample standard deviation over the latest 90 daily observations.
- Safety stock: `Z × daily demand standard deviation × √lead time`, with Z derived from the selected service level.
- Reorder point: sum of selected-method expected daily demand over lead time + safety stock. Forecast mode sums the exact first lead-time days; historical mode multiplies the 30-day average by lead time.
- Days of inventory: latest on-hand inventory divided by average daily demand; blank when recent demand is zero.
- Target stock: selected-method demand across `max(target coverage days, lead time)` + safety stock. Forecast mode sums daily predictions over the exact target window.
- Recommended replenishment: round up `max(0, target stock − current inventory)` to a whole unit.

The target horizon is never shorter than lead time. Forecast output is cached and generated for the UI's full 90-day maximum setting, then validated for consecutive dates and sufficient length; the backend raises an error rather than extrapolating if a required forecast window is missing. Safety-stock variability remains based on historical daily sales, even in forecast mode. “Replenishment required” means on-hand inventory is at or below reorder point; “Potential overstock” means it is above target stock; otherwise it is “Healthy inventory.” The run-out flag compares expected lead-time demand with current on-hand inventory. It is an estimate, not evidence of a historical stockout. On-hand is used as inventory position because reliable open orders and backorders are unavailable. EOQ and complex optimization are intentionally out of scope.

With the default assumptions and **forecast-based demand**, all **100 product-store pairs** fall below their estimated reorder points and all **100** have forecasted lead-time demand above current on-hand. The calculation recommends **428,660 additional units** to reach 30-day target coverage. Historical-demand mode yields 100 replenishment flags and 100 run-out flags with **427,378 units** recommended. These results reflect noisy high daily sales relative to the latest inventory snapshots; they are synthetic planning outputs, not actual purchasing instructions.

Changing assumptions shows how the rules respond without altering thresholds. With forecast demand, **1-day lead time / 7-day coverage** produces 61 replenishment flags, 18 estimated run-outs, and 86,537 units recommended. **3-day lead / 14-day coverage** produces 100, 86, and 194,738 respectively. The default **7 / 30** produces 100, 100, and 428,660. The lower lead time and coverage reduce expected demand and the inventory target; the status distribution is data-driven.

Forecasts now feed inventory planning directly. For example, P0001/S001 has 223 units on hand. Its selected Holt-Winters forecast averages 138.05 units/day over the 30-day coverage window, projects 968.19 units during the next 7 days, and yields safety stock 475.02, reorder point 1,443.21, target stock 4,616.55, and replenishment of 4,394 units. Historical mode for the same pair estimated 125.83 units/day and recommended 4,028 units. The change is due to the actual different demand estimate, not a threshold adjustment.

## Dashboard

- **Sales Analysis** (`app.py`): date/store/product/category filters, revenue and unit KPIs, monthly trends, category/store sales, top products, calendar-month patterns, promotion comparison, and ABC classes.
- **Demand Forecasting** (`pages/1_Demand_Forecasting.py`): product/store selection, historic and test predictions, future forecast, validation/test comparison, selected model, MAE/WAPE, and CSV download.
- **Inventory Management** (`pages/2_Inventory_Management.py`): adjustable lead time, service level, coverage and demand method, forecast- or history-based inventory metrics/status, product/store/status filters, recommendations, and a CSV matching the displayed filtered rows. KPI cards use the same visible product/store/status filters.

## Installation and execution

From the project directory, create and activate a virtual environment, install dependencies, run the tests, and launch the app.

### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
pytest
streamlit run app.py
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
pytest
streamlit run app.py
```

Streamlit opens the Sales Analysis page. Use its multipage navigation to open Demand Forecasting and Inventory Management.

No `.env` file is needed to run the current application. The `.env.example` is an intentionally minimal template because no environment variables, credentials, or external database connections are used. The dataset and SQL query file are located relative to the project source files, so the project does not depend on a particular user or machine path.

## Interview explanation

“I built a small retail planning dashboard using a synthetic daily sales dataset. I cleaned and validated the data, used DuckDB SQL for sales KPIs and ABC analysis, and compared a seven-day moving average with weekly Holt-Winters using chronological validation and a separate test period. The inventory page applies safety-stock and reorder-point formulas using explicit lead-time and service-level assumptions, then gives a simple replenishment quantity. I also documented the dataset’s limits, tested the calculations, and kept the model inputs separate from the dataset’s supplied forecast column.”

## Tests

Focused Pytest cases cover data validation and revenue preparation, SQL-backed calculations, MAE/WAPE including zero demand, forecast holdout leakage, short-history behavior, forecast and historical inventory calculations, forecast horizon validation, stock classification, and Streamlit backend-to-frontend display consistency. The completed suite currently has **22 passing tests**, including all three Streamlit pages through AppTest.

## Known limitations

- Synthetic data patterns are not evidence of business forecasting skill or customer behavior.
- There are only two years of daily records; no stable product master exists, and the recorded seasonal labels are inconsistent within calendar months.
- Sales may be censored by inventory availability. The dataset does not identify lost sales or verified stockouts.
- Lead time, service level, and target coverage are user assumptions. No actual supplier performance or open-order data is available.
- This is a decision-support demonstration, not an automated ordering system.

## Future improvements

Potential next steps, not currently implemented, include testing intermittent-demand methods and prediction intervals; adding backtesting across multiple forecast origins; incorporating reliable product, supplier, purchase-order, and stockout data; and evaluating replenishment policies against service-level and holding-cost objectives. These would require better representative data and should be validated before operational use.
