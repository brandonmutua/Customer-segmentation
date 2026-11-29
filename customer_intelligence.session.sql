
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

DROP TABLE IF EXISTS marts.pit_features;

CREATE TABLE marts.pit_features AS
WITH params AS (
    -- effective end of observation: activity collapses after Aug 2018
    SELECT '2018-09-01'::date AS data_end
),
snapshots AS (
    SELECT d::date AS snapshot_date
    FROM generate_series('2017-06-01'::date, '2018-03-01'::date, interval '1 month') d
),
pay AS (
    SELECT order_id,
           max(installments)                  AS installments,
           bool_or(payment_type = 'credit_card') AS credit_card
    FROM staging.order_payments
    GROUP BY order_id
),
ord AS (
    SELECT e.order_id, e.customer_unique_id, e.purchased_at, e.delivered_at,
           e.payment_total, e.items, e.items_total, e.freight_total, e.delivered_late,
           c.state, p.installments, p.credit_card
    FROM marts.orders_enriched e
    JOIN staging.orders so USING (order_id)
    JOIN staging.customers c ON c.customer_id = so.customer_id
    LEFT JOIN pay p USING (order_id)
    WHERE e.order_status NOT IN ('canceled', 'unavailable')
),
known AS (            -- only orders placed BEFORE each snapshot
    SELECT s.snapshot_date, o.*
    FROM snapshots s
    JOIN ord o ON o.purchased_at < s.snapshot_date
),
feat AS (
    SELECT snapshot_date, customer_unique_id,
           count(DISTINCT purchased_at::date)            AS order_days,   -- ignores split carts
           count(*)                                      AS n_orders,
           sum(payment_total)::numeric(12,2)             AS monetary,
           avg(payment_total)::numeric(12,2)             AS avg_order_value,
           sum(items)                                    AS total_items,
           snapshot_date - max(purchased_at)::date       AS recency_days,
           snapshot_date - min(purchased_at)::date       AS tenure_days,
           (max(purchased_at)::date - min(purchased_at)::date)::numeric
               / NULLIF(count(DISTINCT purchased_at::date) - 1, 0) AS mean_gap_days,
           max(purchased_at)::date                       AS last_order_date,  -- used by the label only, NOT a model feature
           avg(freight_total)::numeric(10,2)             AS avg_freight,
           (sum(freight_total) / NULLIF(sum(items_total), 0))::numeric(6,3) AS freight_ratio,
           -- delivery info only if the delivery had already happened at the snapshot
           avg(extract(epoch FROM delivered_at - purchased_at) / 86400)
               FILTER (WHERE delivered_at < snapshot_date) AS avg_delivery_days,
           avg(delivered_late::int)
               FILTER (WHERE delivered_at < snapshot_date) AS late_delivery_rate,
           avg(installments)::numeric(5,2)               AS avg_installments,
           avg(credit_card::int)::numeric(3,2)           AS credit_card_share,
           (array_agg(state ORDER BY purchased_at DESC))[1] AS state
    FROM known
    GROUP BY 1, 2
),
rev AS (              -- only reviews answered BEFORE the snapshot
    SELECT k.snapshot_date, k.customer_unique_id,
           avg(r.review_score)::numeric(3,2)             AS avg_review_score,
           avg((r.review_score <= 2)::int)::numeric(3,2) AS low_review_share,
           count(*)                                      AS n_reviews
    FROM known k
    JOIN staging.order_reviews r
      ON r.order_id = k.order_id AND r.answered_at < k.snapshot_date
    GROUP BY 1, 2
)
SELECT f.*, r.avg_review_score, r.low_review_share, r.n_reviews,
       -- LABEL (primary): a return on a LATER calendar day within 180 days after the snapshot
       EXISTS (
           SELECT 1 FROM marts.orders_enriched o
           WHERE o.customer_unique_id = f.customer_unique_id
             AND o.purchased_at >= f.snapshot_date
             AND o.purchased_at <  f.snapshot_date + 180
             AND o.purchased_at::date > f.last_order_date
             AND o.order_status NOT IN ('canceled', 'unavailable')
       ) AS bought_again_180d,
       -- LABEL (sensitivity): 270 days, NULL where the window is not fully observable
       CASE WHEN f.snapshot_date + 270 <= (SELECT data_end FROM params) THEN
           EXISTS (
               SELECT 1 FROM marts.orders_enriched o
               WHERE o.customer_unique_id = f.customer_unique_id
                 AND o.purchased_at >= f.snapshot_date
                 AND o.purchased_at <  f.snapshot_date + 270
                 AND o.purchased_at::date > f.last_order_date
                 AND o.order_status NOT IN ('canceled', 'unavailable')
           )
       END AS bought_again_270d
FROM feat f
LEFT JOIN rev r USING (snapshot_date, customer_unique_id);

CREATE INDEX ON marts.pit_features (snapshot_date);

--vapidationg 
-- 1. Leakage check: must return 0 rows
SELECT f.snapshot_date, f.customer_unique_id
FROM marts.pit_features f
JOIN marts.orders_enriched o USING (customer_unique_id)
WHERE o.order_status NOT IN ('canceled', 'unavailable')
GROUP BY f.snapshot_date, f.customer_unique_id, f.order_days
HAVING f.order_days <> count(DISTINCT o.purchased_at::date)
                       FILTER (WHERE o.purchased_at < f.snapshot_date)
LIMIT 10;

-- 2. Must match the counts you just got (11172/176 ... 56630/670)
SELECT snapshot_date, count(*) AS customers,
       count(*) FILTER (WHERE bought_again_180d) AS positives_180d,
       round(100.0 * avg(bought_again_180d::int), 2) AS pct_180d,
       count(bought_again_270d) AS rows_with_270d_label
FROM marts.pit_features GROUP BY 1 ORDER BY 1;

-- 3. Recency must be at least 1 day (an order can't happen on or after the snapshot)
SELECT count(*) AS bad_rows FROM marts.pit_features WHERE recency_days < 1 OR tenure_days < 1;
-- one row per customer 
DROP TABLE IF EXISTS marts.segmentation_features;

CREATE TABLE marts.segmentation_features AS
WITH params AS (
    SELECT '2018-09-01'::date AS snapshot_date
),
delivered AS (
    SELECT *
    FROM marts.orders_enriched
    WHERE order_status = 'delivered'
)
SELECT d.customer_unique_id,
       (SELECT snapshot_date FROM params)                                   AS snapshot_date,
       (SELECT snapshot_date FROM params) - max(d.purchased_at)::date       AS recency_days,
       count(DISTINCT d.purchased_at::date)                                 AS frequency,   -- distinct order days
       count(*)                                                             AS n_orders,
       sum(d.payment_total)::numeric(12,2)                                  AS monetary,
       avg(d.review_score)::numeric(3,2)                                    AS avg_review_score,
       avg(extract(epoch FROM d.delivered_at - d.purchased_at) / 86400)::numeric(6,2) AS avg_delivery_days,
       avg(d.freight_total)::numeric(10,2)                                  AS avg_freight,
       min(d.purchased_at)::date                                            AS first_order_date,
       max(d.purchased_at)::date                                            AS last_order_date
FROM delivered d
GROUP BY d.customer_unique_id;

ALTER TABLE marts.segmentation_features ADD PRIMARY KEY (customer_unique_id);

--validating the one row per customer 
-- 1. Customers, and share who ordered on more than one day
SELECT count(*) AS customers,
       round(100.0 * avg((frequency > 1)::int), 2) AS pct_repeat_customers
FROM marts.segmentation_features;

-- 2. Revenue must match the order-level table exactly
SELECT (SELECT sum(monetary) FROM marts.segmentation_features) AS segmentation_revenue,
       (SELECT sum(payment_total) FROM marts.orders_enriched WHERE order_status = 'delivered') AS delivered_revenue;

-- 3. Sanity: recency must be positive, and missing values should be small
SELECT count(*) FILTER (WHERE recency_days < 1)           AS bad_recency,
       count(*) FILTER (WHERE avg_review_score IS NULL)    AS no_review,
       count(*) FILTER (WHERE avg_delivery_days IS NULL)   AS no_delivery_time,
       count(*) FILTER (WHERE monetary = 0)                AS zero_monetary
FROM marts.segmentation_features;