
SELECT count(*) FROM marts.customer_rfm;
--  row count per table 
SELECT 'customers' AS tbl, count(*) FROM staging.customers
UNION ALL SELECT 'orders', count(*) FROM staging.orders
UNION ALL SELECT 'order_items', count(*) FROM staging.order_items
UNION ALL SELECT 'order_payments', count(*) FROM staging.order_payments
UNION ALL SELECT 'order_reviews', count(*) FROM staging.order_reviews
UNION ALL SELECT 'products', count(*) FROM staging.products
UNION ALL SELECT 'sellers', count(*) FROM staging.sellers;

--data range of the data 

SELECT min(purchased_at)::date AS first_order,
       max(purchased_at)::date AS last_order,
       count(DISTINCT customer_unique_id) AS unique_customers
FROM marts.orders_enriched;

-- order by status 
SELECT order_status, count(*) AS orders,
       round(100.0 * count(*) / sum(count(*)) OVER (), 2) AS pct
FROM staging.orders
GROUP BY order_status ORDER BY orders DESC;
-- missing values in ordes (showing why some dates are empty )
SELECT count(*) AS total,
       count(*) FILTER (WHERE approved_at IS NULL)  AS no_approval,
       count(*) FILTER (WHERE shipped_at IS NULL)   AS no_shipping,
       count(*) FILTER (WHERE delivered_at IS NULL) AS no_delivery
FROM staging.orders;
-- monthly order by revenue 

SELECT date_trunc('month', purchased_at)::date AS month,
       count(*) AS orders,
       round(sum(payment_total)) AS revenue,
       round(avg(payment_total), 2) AS avg_order_value
FROM marts.orders_enriched
WHERE order_status NOT IN ('canceled', 'unavailable')
GROUP BY 1 ORDER BY 1;

--order by the day of the week 

SELECT to_char(purchased_at, 'Dy') AS weekday,
       extract(hour FROM purchased_at) AS hour,
       count(*) AS orders
FROM marts.orders_enriched
GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 15;

--where customere live 
SELECT state ,count(*) AS customers,
        round(100.0 * count(*)/ sum(count(*)) OVER(),1) AS pct
        FROM staging.customers
        GROUP  BY state ORDER BY customers DESC LIMIT 15;

--how many orders per customer 
SELECT frequency AS orders_placed , count(*) AS customer
FROM marts.customer_rfm
GROUP BY 1 order by 1;
--spend distribution (is revenue concentration in a few customer?)
SELECT ntile AS spend_decile,
       count(*) AS customers,
       round(sum(monetary)) AS revenue,
       round(100.0 * sum(monetary) / sum(sum(monetary)) OVER (), 1) AS pct_revenue
FROM (SELECT monetary, ntile(10) OVER (ORDER BY monetary DESC) AS ntile
      FROM marts.customer_rfm) t
GROUP BY ntile ORDER BY ntile;
--Top categories by revenue 
SELECT p.category,
       count(*) AS items_sold,
       round(sum(i.price)) AS revenue,
       round(avg(i.price), 2) AS avg_price
FROM staging.order_items i
JOIN staging.products p USING (product_id)
GROUP BY p.category ORDER BY revenue DESC LIMIT 10;
--seller concentration 
SELECT seller_id, count(DISTINCT order_id) AS orders, round(sum(price)) AS revenue
FROM staging.order_items
GROUP BY seller_id ORDER BY revenue DESC LIMIT 10;
--payment 
SELECT payment_type, count(*) AS payments,
       round(avg(payment_value), 2) AS avg_value,
       round(avg(installments), 1) AS avg_installments
FROM staging.order_payments
GROUP BY payment_type ORDER BY payments DESC;
--delivery time and latness
SELECT round(avg(extract(epoch FROM delivered_at - purchased_at) / 86400)::numeric, 1) AS avg_days_to_deliver,
       round(100.0 * avg(delivered_late::int), 1) AS pct_late
FROM marts.orders_enriched
WHERE order_status = 'delivered';
--reviews distribution 
SELECT review_score, count(*) AS reviews,
       round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS pct
FROM staging.order_reviews
GROUP BY review_score ORDER BY review_score;
--does late delivery lower the review score 
SELECT delivered_late, count(*) AS orders, round(avg(review_score), 2) AS avg_score
FROM marts.orders_enriched
WHERE order_status = 'delivered' AND delivered_late IS NOT NULL
GROUP BY delivered_late;
--orders with no items or payment 
SELECT count(*) FILTER (WHERE items = 0)         AS orders_without_items,
       count(*) FILTER (WHERE payment_total = 0) AS orders_without_payment
FROM marts.orders_enriched;
--duplicates that should not exist 
SELECT order_id FROM staging.orders GROUP BY order_id HAVING count(*) > 1;
SELECT customer_unique_id FROM marts.customer_rfm GROUP BY 1 HAVING count(*) > 1;

-- . Where does the data end?
SELECT max(purchased_at)::date AS last_order FROM marts.orders_enriched;

-- . How many repeat orders are same-day (probably split carts)?
WITH ranked AS (
    SELECT customer_unique_id, purchased_at,
           lag(purchased_at) OVER (PARTITION BY customer_unique_id ORDER BY purchased_at) AS prev
    FROM marts.orders_enriched
    WHERE order_status NOT IN ('canceled', 'unavailable')
)
SELECT count(*) AS repeat_orders,
       count(*) FILTER (WHERE purchased_at::date = prev::date) AS same_day,
       round(100.0 * count(*) FILTER (WHERE purchased_at::date = prev::date) / count(*), 1) AS pct_same_day
FROM ranked WHERE prev IS NOT NULL;

-- building the point in time features 
CREATE INDEX IF NOT EXISTS idx_oe_cust_time
ON marts.orders_enriched (customer_unique_id, purchased_at);

DROP TABLE IF EXISTS marts.customer_features_pit;

CREATE TABLE marts.customer_features_pit AS
WITH snapshots AS (
    -- 8 monthly snapshots; the last one must be >= 270 days before 2018-10-17
    SELECT d::date AS snapshot_date
    FROM generate_series('2017-06-01'::date, '2018-01-01'::date, interval '1 month') d
),
orders_known AS (
    -- only orders placed BEFORE each snapshot
    SELECT s.snapshot_date, o.customer_unique_id, o.purchased_at, o.payment_total, o.items,
           CASE WHEN o.delivered_at < s.snapshot_date THEN o.delivered_late END AS delivered_late
    FROM snapshots s
    JOIN marts.orders_enriched o ON o.purchased_at < s.snapshot_date
    WHERE o.order_status NOT IN ('canceled', 'unavailable')
),
feat AS (
    SELECT snapshot_date, customer_unique_id,
           count(DISTINCT purchased_at::date)      AS frequency,   -- distinct days, ignores split carts
           sum(payment_total)::numeric(12,2)       AS monetary,
           avg(payment_total)::numeric(12,2)       AS avg_order_value,
           sum(items)                              AS total_items,
           snapshot_date - max(purchased_at)::date AS recency_days,
           snapshot_date - min(purchased_at)::date AS tenure_days,
           max(purchased_at)::date                 AS last_order_date,
           avg(delivered_late::int)::numeric(3,2)  AS late_delivery_rate
    FROM orders_known
    GROUP BY 1, 2
),
rev AS (
    -- only reviews answered BEFORE the snapshot
    SELECT s.snapshot_date, o.customer_unique_id,
           avg(r.review_score)::numeric(3,2) AS avg_review_score
    FROM snapshots s
    JOIN staging.order_reviews r ON r.answered_at < s.snapshot_date
    JOIN marts.orders_enriched o USING (order_id)
    WHERE o.purchased_at < s.snapshot_date
    GROUP BY 1, 2
)
SELECT f.snapshot_date, f.customer_unique_id, f.frequency, f.monetary, f.avg_order_value,
       f.total_items, f.recency_days, f.tenure_days, f.late_delivery_rate,
       r.avg_review_score,
       -- LABEL: a real return (later calendar day) within 270 days AFTER the snapshot
       EXISTS (
           SELECT 1 FROM marts.orders_enriched o
           WHERE o.customer_unique_id = f.customer_unique_id
             AND o.purchased_at >= f.snapshot_date
             AND o.purchased_at <  f.snapshot_date + 270
             AND o.purchased_at::date > f.last_order_date
             AND o.order_status NOT IN ('canceled', 'unavailable')
       ) AS bought_again_270d
FROM feat f
LEFT JOIN rev r USING (snapshot_date, customer_unique_id);

CREATE INDEX ON marts.customer_features_pit (snapshot_date);

---validating the point in time 
--  Leakage check: must return 0 rows
SELECT f.snapshot_date, f.customer_unique_id
FROM marts.customer_features_pit f
JOIN marts.orders_enriched o USING (customer_unique_id)
GROUP BY f.snapshot_date, f.customer_unique_id, f.frequency
HAVING f.frequency <> count(DISTINCT o.purchased_at::date)
        FILTER (WHERE o.purchased_at < f.snapshot_date
                AND o.order_status NOT IN ('canceled','unavailable'))
LIMIT 10;

--  Label rate per snapshot: expect roughly 1-3%, fairly stable
SELECT snapshot_date, count(*) AS customers,
       count(*) FILTER (WHERE bought_again_270d) AS positives,
       round(100.0 * avg(bought_again_270d::int), 2) AS pct_bought_again
FROM marts.customer_features_pit
GROUP BY 1 ORDER BY 1;

-- 3. Nothing from the future: recency must never be negative
SELECT count(*) AS bad_rows
FROM marts.customer_features_pit
WHERE recency_days < 0 OR tenure_days < 0;