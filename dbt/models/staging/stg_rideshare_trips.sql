-- stg_rideshare_trips.sql
-- Staging layer: clean and type-cast raw rideshare trip data

{{ config(materialized='view') }}

WITH source AS (
    SELECT * FROM {{ source('raw', 'rideshare_trips') }}
),

cleaned AS (
    SELECT
        trip_id,
        CAST(trip_datetime AS TIMESTAMP)                            AS trip_datetime,
        CAST(trip_date AS DATE)                                     AS trip_date,
        CAST(trip_hour AS SMALLINT)                                 AS trip_hour,
        CAST(day_of_week AS SMALLINT)                               AS day_of_week,
        TRIM(day_name)                                              AS day_name,
        TRIM(city)                                                  AS city,
        TRIM(vehicle_type)                                          AS vehicle_type,
        ROUND(CAST(distance_km AS NUMERIC), 2)                     AS distance_km,
        ROUND(CAST(fare_eur AS NUMERIC), 2)                        AS fare_eur,
        TRIM(status)                                                AS status,
        TRIM(payment_method)                                        AS payment_method,
        TRIM(driver_cancel_reason)                                  AS driver_cancel_reason,
        TRIM(customer_cancel_reason)                                AS customer_cancel_reason,
        TRIM(incomplete_reason)                                     AS incomplete_reason,
        CAST(customer_rating AS NUMERIC(3,1))                      AS customer_rating,
        CAST(driver_rating AS NUMERIC(3,1))                        AS driver_rating,
        CAST(nearby_db_delay_min AS INTEGER)                       AS nearby_db_delay_min,
        ROUND(CAST(surge_multiplier AS NUMERIC), 2)                AS surge_multiplier,

        -- Derived columns
        CASE
            WHEN status = 'Completed' THEN TRUE
            ELSE FALSE
        END                                                         AS is_completed,

        CASE
            WHEN day_of_week IN (5, 6) THEN TRUE
            ELSE FALSE
        END                                                         AS is_weekend,

        CASE
            WHEN trip_hour BETWEEN 7 AND 9 THEN 'Morning Rush'
            WHEN trip_hour BETWEEN 17 AND 19 THEN 'Evening Rush'
            WHEN trip_hour BETWEEN 10 AND 16 THEN 'Daytime'
            WHEN trip_hour BETWEEN 20 AND 23 THEN 'Evening'
            ELSE 'Night'
        END                                                         AS time_period,

        CASE
            WHEN nearby_db_delay_min = 0 THEN 'No Delay'
            WHEN nearby_db_delay_min < 5 THEN 'Minimal'
            WHEN nearby_db_delay_min < 15 THEN 'Minor'
            WHEN nearby_db_delay_min < 30 THEN 'Moderate'
            ELSE 'Severe'
        END                                                         AS nearby_delay_category

    FROM source
    WHERE
        trip_id IS NOT NULL
        AND fare_eur > 0
        AND distance_km > 0
)

SELECT * FROM cleaned
