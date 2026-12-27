-- Q1
SELECT count(*) AS delivered_orders FROM orders;
-- Q2
SELECT city, round(sum(gmv-refund_gmv),2) AS net_gmv FROM orders WHERE since_launch GROUP BY city ORDER BY net_gmv DESC;
-- Q3
SELECT round(100.0*avg((daypart='night')::INT),2) AS night_share_pct FROM orders WHERE since_launch;
-- Q4
SELECT daypart, round(avg(gmv),2) AS aov FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q5
SELECT daypart, round(100.0*avg((delivered_minutes<=promised_minutes)::INT),2) AS on_time_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q6
SELECT daypart, round((sum(net_revenue-rider_cost-packaging)
  - CASE WHEN daypart='night' THEN (SELECT sum(store_cost) FROM store_nights) ELSE 0 END)/count(*),2) AS cm_per_order
FROM orders WHERE since_launch GROUP BY daypart ORDER BY 1 DESC;
-- Q7
WITH o AS (SELECT city, sum(net_revenue-rider_cost-packaging) c, count(*) n FROM orders WHERE since_launch AND daypart='night' GROUP BY 1),
s AS (SELECT city, sum(store_cost) sc FROM store_nights GROUP BY 1)
SELECT city, round((c-sc)/n,2) AS cm_per_night_order FROM o JOIN s USING(city) ORDER BY 2;
-- Q8
SELECT round(100.0*avg((n>=2)::INT),2) AS night_repeat_pct FROM
 (SELECT customer_id, count(*) n FROM orders WHERE since_launch AND daypart='night' GROUP BY 1);
-- Q9
SELECT daypart, round(100.0*sum(refund_gmv)/sum(gmv),2) AS refund_rate_pct FROM orders WHERE since_launch GROUP BY 1 ORDER BY 1 DESC;
-- Q10
SELECT (SELECT count(*) FROM raw)-(SELECT count(*) FROM dedup) AS duplicate_rows_removed;
-- Q11
SELECT count(*) AS utc_raw_rows FROM raw WHERE created_at LIKE '%Z';
-- Q12
WITH u AS (SELECT a.customer_id, a.experiment_group, count(o.order_id) n FROM assignment a
  LEFT JOIN orders o ON o.customer_id=a.customer_id AND o.since_launch AND o.daypart='night' GROUP BY 1,2),
g AS (SELECT experiment_group, count(*) users, sum(n) night_orders, avg(n) per_user FROM u GROUP BY 1)
SELECT experiment_group, users, night_orders, round(per_user,4) AS per_user,
  round(100*(per_user/(SELECT per_user FROM g WHERE experiment_group='control')-1),2) AS lift_pct FROM g ORDER BY 1;
