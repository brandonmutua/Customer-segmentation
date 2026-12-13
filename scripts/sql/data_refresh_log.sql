-- Records one data refresh in marts.data_refresh_log.
-- Run it AFTER a data load, as the warehouse owner (never as the API's read-only role):
--   bash scripts/record_data_refresh.sh "short note"
-- The note is shown publicly by the API. Do not put anything sensitive in it.
CREATE TABLE IF NOT EXISTS marts.data_refresh_log (
    id                          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    recorded_at                 timestamptz NOT NULL DEFAULT now(),
    note                        text NOT NULL CHECK (length(btrim(note)) BETWEEN 1 AND 200),
    orders_rows                 bigint NOT NULL,
    customer_summary_rows       bigint NOT NULL,
    segmentation_rows           bigint NOT NULL,
    feature_rows                bigint NOT NULL,
    segmentation_snapshot_date  date,
    last_feature_snapshot       date,
    delivered_revenue           numeric(16,2) NOT NULL
);

-- The API reads this table through its read-only role.
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'cvi_readonly') THEN
        GRANT SELECT ON marts.data_refresh_log TO cvi_readonly;
    END IF;
END
$$;

INSERT INTO marts.data_refresh_log (
    note, orders_rows, customer_summary_rows, segmentation_rows, feature_rows,
    segmentation_snapshot_date, last_feature_snapshot, delivered_revenue
)
SELECT
    :'note',
    (SELECT count(*) FROM marts.orders_enriched),
    (SELECT count(*) FROM marts.customer_rfm),
    (SELECT count(*) FROM marts.segmentation_features),
    (SELECT count(*) FROM marts.pit_features),
    (SELECT min(snapshot_date) FROM marts.segmentation_features),
    (SELECT max(snapshot_date) FROM marts.pit_features),
    (SELECT round(sum(payment_total), 2) FROM marts.orders_enriched WHERE order_status = 'delivered')
RETURNING id, recorded_at, note;
