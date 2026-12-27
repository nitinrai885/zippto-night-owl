CREATE OR REPLACE TABLE raw AS SELECT * FROM read_csv('data/raw/orders.csv', header=true, all_varchar=true);
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('data/raw/stores.csv', header=true);
CREATE OR REPLACE TABLE assignment AS SELECT * FROM read_csv('data/raw/experiment_assignment.csv', header=true);
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv('data/raw/customers.csv', header=true);
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('data/raw/cost_rider_by_hour.csv', header=true);

-- UTC rows end in 'Z' (all legacy_pos): add 5h30m. City spellings mapped to 4 names.
CREATE OR REPLACE TABLE std AS
SELECT order_id, customer_id, store_id, rider_id, status, source_system,
  CASE lower(trim(city)) WHEN 'bombay' THEN 'Mumbai' WHEN 'mumbai' THEN 'Mumbai'
    WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'gurgaon' THEN 'Gurugram' WHEN 'gurugram' THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad' END AS city,
  CASE WHEN created_at LIKE '%Z'
    THEN strptime(created_at, '%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE
    ELSE strptime(created_at, '%Y-%m-%d %H:%M:%S') END AS ts_ist,
  CAST(gmv AS DECIMAL(12,2)) gmv, CAST(discount AS DECIMAL(12,2)) discount,
  CAST(delivery_fee AS DECIMAL(12,2)) delivery_fee, promo_code,
  CAST(promised_minutes AS INT) promised_minutes,
  CAST(TRY_CAST(delivered_minutes AS DOUBLE) AS INT) delivered_minutes,
  lower(is_test)='true' AS is_test
FROM raw;

-- Duplicates share order_id and agree on every field after standardising.
CREATE OR REPLACE TABLE dedup AS SELECT * FROM std
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system) = 1;
CREATE OR REPLACE TABLE no_test AS SELECT * FROM dedup WHERE NOT is_test;

-- Refunds: negative rows with id '<order_id>-R'.
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refund_gmv
FROM no_test WHERE status='REFUNDED' GROUP BY 1;

CREATE OR REPLACE TABLE orders AS
SELECT o.* EXCLUDE (is_test), coalesce(r.refund_gmv,0) AS refund_gmv,
  CASE WHEN hour(ts_ist) < 4 THEN 'night' ELSE 'day' END AS daypart,
  ts_ist >= TIMESTAMP '2026-09-28' AS since_launch,
  1 + date_diff('day', DATE '2026-08-03', CAST(ts_ist AS DATE))//7 AS week,
  a.experiment_group,
  0.22*(gmv-discount)+delivery_fee AS net_revenue, c.rider_cost_per_order AS rider_cost, 7.0 AS packaging
FROM no_test o
LEFT JOIN refunds r USING(order_id)
LEFT JOIN assignment a USING(customer_id)
JOIN rider_cost c ON c.hour = hour(o.ts_ist)
WHERE status='DELIVERED';

-- Every night-enabled store for every night since launch, including empty ones.
CREATE OR REPLACE TABLE store_nights AS
SELECT s.store_id, s.city, d.night, 2300.0 AS store_cost, count(o.order_id) AS orders
FROM stores s
CROSS JOIN (SELECT CAST(x AS DATE) night FROM range(TIMESTAMP '2026-09-28',
  (SELECT max(CAST(ts_ist AS DATE)) FROM orders)::TIMESTAMP + INTERVAL 1 DAY, INTERVAL 1 DAY) t(x)) d
LEFT JOIN orders o ON o.store_id=s.store_id AND CAST(o.ts_ist AS DATE)=d.night AND o.daypart='night'
WHERE s.night_enabled GROUP BY ALL;
