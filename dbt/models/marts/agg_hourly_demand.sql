-- agg_hourly_demand.sql
-- Hourly demand aggregation by city — used for ML features and dashboard

{{ config(materialized='table') }}

WITH trips AS (
    SELECT * FROM {{ ref('fct_trips') }}
),

hourly AS (
    SELECT
        trip_date,
        trip_hour,
        city,
        day_of_week,
        is_weekend,
        time_period,

        -- Volume metrics
        COUNT(trip_id)                                             AS total_trips,
        SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)             AS completed_trips,
        SUM(CASE WHEN status = 'Driver Cancelled' THEN 1 ELSE 0 END)   AS driver_cancellations,
        SUM(CASE WHEN status = 'Customer Cancelled' THEN 1 ELSE 0 END) AS customer_cancellations,
        SUM(CASE WHEN status = 'Incomplete' THEN 1 ELSE 0 END)    AS incomplete_trips,

        -- Revenue metrics
        ROUND(SUM(CASE WHEN is_completed THEN fare_eur ELSE 0 END), 2)      AS total_revenue_eur,
        ROUND(AVG(CASE WHEN is_completed THEN fare_eur END), 2)             AS avg_fare_eur,
        ROUND(MAX(CASE WHEN is_completed THEN fare_eur END), 2)             AS max_fare_eur,

        -- Distance metrics
        ROUND(AVG(CASE WHEN is_completed THEN distance_km END), 2)          AS avg_distance_km,
        ROUND(SUM(CASE WHEN is_completed THEN distance_km ELSE 0 END), 2)   AS total_distance_km,

        -- Rating metrics
        ROUND(AVG(customer_rating), 2)                             AS avg_customer_rating,
        ROUND(AVG(driver_rating), 2)                               AS avg_driver_rating,

        -- Delay context
        ROUND(AVG(area_avg_delay_min), 2)                          AS avg_db_delay_min,
        SUM(area_severe_delays)                                    AS total_severe_delays,
        ROUND(AVG(surge_multiplier), 2)                            AS avg_surge_multiplier,

        -- Completion rate
        ROUND(
            SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)::NUMERIC
            / NULLIF(COUNT(trip_id), 0) * 100, 2
        )                                                          AS completion_rate_pct,

        -- Cancellation rate
        ROUND(
            (SUM(CASE WHEN status = 'Driver Cancelled' THEN 1 ELSE 0 END)
            + SUM(CASE WHEN status = 'Customer Cancelled' THEN 1 ELSE 0 END))::NUMERIC
            / NULLIF(COUNT(trip_id), 0) * 100, 2
        )                                                          AS cancellation_rate_pct

    FROM trips
    GROUP BY
        trip_date,
        trip_hour,
        city,
        day_of_week,
        is_weekend,
        time_period
)

SELECT * FROM hourly
ORDER BY trip_date, trip_hour, city
