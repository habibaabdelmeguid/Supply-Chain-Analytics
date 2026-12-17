-- QUERY: overview
SELECT
    COALESCE(SUM(Revenue), 0) AS total_revenue,
    COALESCE(SUM("Units Sold"), 0) AS total_units_sold,
    COUNT(DISTINCT "Product ID") AS product_count,
    COUNT(DISTINCT "Store ID") AS store_count
FROM sales

-- QUERY: daily_sales
SELECT Date, SUM("Units Sold") AS units_sold, SUM(Revenue) AS revenue
FROM sales
GROUP BY Date
ORDER BY Date

-- QUERY: monthly_sales
SELECT
    DATE_TRUNC('month', Date) AS month,
    SUM("Units Sold") AS units_sold,
    SUM(Revenue) AS revenue
FROM sales
GROUP BY DATE_TRUNC('month', Date)
ORDER BY month

-- QUERY: sales_by_category
SELECT
    Category,
    SUM("Units Sold") AS units_sold,
    SUM(Revenue) AS revenue
FROM sales
GROUP BY Category
ORDER BY revenue DESC

-- QUERY: sales_by_store
SELECT
    "Store ID" AS store_id,
    SUM("Units Sold") AS units_sold,
    SUM(Revenue) AS revenue
FROM sales
GROUP BY "Store ID"
ORDER BY revenue DESC

-- QUERY: top_products
SELECT
    "Product ID" AS product_id,
    SUM("Units Sold") AS units_sold,
    SUM(Revenue) AS revenue
FROM sales
GROUP BY "Product ID"
ORDER BY units_sold DESC, revenue DESC

-- QUERY: slow_products
SELECT
    "Product ID" AS product_id,
    SUM("Units Sold") AS units_sold,
    SUM(Revenue) AS revenue
FROM sales
GROUP BY "Product ID"
ORDER BY units_sold ASC, revenue ASC

-- QUERY: seasonality
SELECT
    CAST(STRFTIME(Date, '%m') AS INTEGER) AS month_number,
    STRFTIME(Date, '%b') AS month,
    SUM("Units Sold") AS units_sold,
    SUM("Units Sold") / COUNT(DISTINCT Date) AS average_daily_units
FROM sales
GROUP BY month_number, month
ORDER BY month_number

-- QUERY: promotion_comparison
SELECT
    CASE WHEN "Holiday/Promotion" = 1 THEN 'Promotion' ELSE 'No promotion' END AS promotion_status,
    COUNT(*) AS observations,
    SUM("Units Sold") AS units_sold,
    AVG("Units Sold") AS average_units_per_record,
    SUM(Revenue) AS revenue
FROM sales
GROUP BY CASE WHEN "Holiday/Promotion" = 1 THEN 'Promotion' ELSE 'No promotion' END
ORDER BY promotion_status

-- QUERY: abc_classification
WITH product_value AS (
    SELECT
        "Product ID" AS product_id,
        SUM(Revenue) AS revenue
    FROM sales
    GROUP BY "Product ID"
),
cumulative_value AS (
    SELECT
        product_id,
        revenue,
        SUM(revenue) OVER (ORDER BY revenue DESC, product_id) AS cumulative_revenue,
        SUM(revenue) OVER () AS total_revenue
    FROM product_value
)
SELECT
    product_id,
    revenue,
    cumulative_revenue / NULLIF(total_revenue, 0) AS cumulative_revenue_share,
    CASE
        WHEN cumulative_revenue / NULLIF(total_revenue, 0) <= 0.80 THEN 'A'
        WHEN cumulative_revenue / NULLIF(total_revenue, 0) <= 0.95 THEN 'B'
        ELSE 'C'
    END AS abc_class
FROM cumulative_value
ORDER BY revenue DESC, product_id
