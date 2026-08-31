-- stg_db_delays.sql
-- Staging layer: clean and type-cast Deutsche Bahn delay data

{{ config(materialized='view') }}

WITH source AS (
    SELECT * FROM {{ source('raw', 'db_delays') }}
),

cleaned AS (
    SELECT
        delay_id,
        CAST(event_datetime AS TIMESTAMP)                          AS event_datetime,
        CAST(event_date AS DATE)                                   AS event_date,
        CAST(event_hour AS SMALLINT)                               AS event_hour,
        CAST(day_of_week AS SMALLINT)                              AS day_of_week,
        TRIM(route)                                                AS route,
        CAST(route_distance_km AS INTEGER)                         AS route_distance_km,
        CAST(delay_minutes AS INTEGER)                             AS delay_minutes,
        TRIM(delay_category)                                       AS delay_category,
        TRIM(delay_cause)                                          AS delay_cause,
        TRIM(train_type)                                           AS train_type,
        COALESCE(CAST(passengers_affected AS INTEGER), 0)          AS passengers_affected,

        -- Derived
        CASE WHEN delay_minutes >= 30 THEN TRUE ELSE FALSE END     AS is_severe_delay,
        CASE WHEN delay_minutes = 0 THEN TRUE ELSE FALSE END       AS is_on_time,

        -- Extract cities from route
        SPLIT_PART(TRIM(route), '-', 1)                            AS origin_city,
        SPLIT_PART(TRIM(route), '-', 2)                            AS destination_city

    FROM source
    WHERE
        delay_id IS NOT NULL
        AND delay_minutes >= 0
)

SELECT * FROM cleaned
