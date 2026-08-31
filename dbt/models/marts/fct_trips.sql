-- fct_trips.sql
-- Fact table: one row per trip, enriched with delay context

{{ config(
    materialized='table',
    indexes=[
        {'columns': ['trip_date'], 'type': 'btree'},
        {'columns': ['city'], 'type': 'btree'},
        {'columns': ['status'], 'type': 'btree'},
    ]
) }}

WITH trips AS (
    SELECT * FROM {{ ref('stg_rideshare_trips') }}
),

delays_daily AS (
    SELECT
        event_date,
        event_hour,
        AVG(delay_minutes)                                         AS avg_delay_min,
        MAX(delay_minutes)                                         AS max_delay_min,
        COUNT(delay_id)                                            AS total_delay_events,
        SUM(CASE WHEN is_severe_delay THEN 1 ELSE 0 END)          AS severe_delay_events
    FROM {{ ref('stg_db_delays') }}
    GROUP BY event_date, event_hour
)

SELECT
    t.trip_id,
    t.trip_datetime,
    t.trip_date,
    t.trip_hour,
    t.day_of_week,
    t.day_name,
    t.city,
    t.vehicle_type,
    t.distance_km,
    t.fare_eur,
    t.fare_eur * t.surge_multiplier                               AS adjusted_fare_eur,
    t.status,
    t.payment_method,
    t.driver_cancel_reason,
    t.customer_cancel_reason,
    t.incomplete_reason,
    t.customer_rating,
    t.driver_rating,
    t.surge_multiplier,
    t.is_completed,
    t.is_weekend,
    t.time_period,
    t.nearby_db_delay_min,
    t.nearby_delay_category,

    -- Enriched delay context from DB data
    COALESCE(d.avg_delay_min, 0)                                  AS area_avg_delay_min,
    COALESCE(d.max_delay_min, 0)                                  AS area_max_delay_min,
    COALESCE(d.total_delay_events, 0)                             AS area_delay_events,
    COALESCE(d.severe_delay_events, 0)                            AS area_severe_delays,

    -- Revenue classification
    CASE
        WHEN t.fare_eur >= 40 THEN 'High Value'
        WHEN t.fare_eur >= 20 THEN 'Medium Value'
        ELSE 'Standard'
    END                                                           AS fare_tier

FROM trips t
LEFT JOIN delays_daily d
    ON t.trip_date = d.event_date
    AND t.trip_hour = d.event_hour
