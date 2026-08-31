-- agg_city_performance.sql
-- City-level performance metrics for dashboard KPI cards

{{ config(materialized='table') }}

SELECT
    city,
    COUNT(trip_id)                                                 AS total_trips,
    SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)                 AS completed_trips,
    ROUND(AVG(CASE WHEN is_completed THEN fare_eur END), 2)        AS avg_fare_eur,
    ROUND(SUM(CASE WHEN is_completed THEN fare_eur ELSE 0 END), 2) AS total_revenue_eur,
    ROUND(AVG(CASE WHEN is_completed THEN distance_km END), 2)     AS avg_distance_km,
    ROUND(AVG(customer_rating), 2)                                 AS avg_customer_rating,
    ROUND(AVG(driver_rating), 2)                                   AS avg_driver_rating,
    ROUND(
        SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)::NUMERIC
        / NULLIF(COUNT(trip_id), 0) * 100, 2
    )                                                              AS completion_rate_pct,
    ROUND(
        SUM(CASE WHEN status = 'Driver Cancelled' THEN 1 ELSE 0 END)::NUMERIC
        / NULLIF(COUNT(trip_id), 0) * 100, 2
    )                                                              AS driver_cancel_rate_pct,
    ROUND(AVG(area_avg_delay_min), 2)                              AS avg_nearby_delay_min,
    COUNT(DISTINCT trip_date)                                      AS active_days,
    ROUND(COUNT(trip_id)::NUMERIC / NULLIF(COUNT(DISTINCT trip_date), 0), 1) AS avg_daily_trips

FROM {{ ref('fct_trips') }}
GROUP BY city
ORDER BY total_revenue_eur DESC
