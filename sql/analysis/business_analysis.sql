-- ============================================================
-- Urban Mobility Intelligence Platform
-- Business SQL Analysis — 20 Queries
-- Author: Saumil (Say)
-- ============================================================


-- ============================================================
-- 1. OVERALL BOOKING FUNNEL
-- ============================================================
SELECT
    status,
    COUNT(*)                                                        AS total_trips,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2)             AS pct_of_total
FROM marts.fct_trips
GROUP BY status
ORDER BY total_trips DESC;


-- ============================================================
-- 2. DAILY REVENUE TREND (Last 30 Days)
-- ============================================================
SELECT
    trip_date,
    SUM(CASE WHEN is_completed THEN fare_eur ELSE 0 END)           AS daily_revenue,
    COUNT(CASE WHEN is_completed THEN 1 END)                       AS completed_trips,
    ROUND(AVG(CASE WHEN is_completed THEN fare_eur END), 2)        AS avg_fare
FROM marts.fct_trips
WHERE trip_date >= CURRENT_DATE - INTERVAL '30 days'
GROUP BY trip_date
ORDER BY trip_date;


-- ============================================================
-- 3. VEHICLE TYPE PERFORMANCE MATRIX
-- ============================================================
SELECT
    vehicle_type,
    COUNT(*)                                                        AS total_bookings,
    SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)                  AS completed,
    ROUND(AVG(CASE WHEN is_completed THEN fare_eur END), 2)        AS avg_fare,
    ROUND(SUM(CASE WHEN is_completed THEN fare_eur ELSE 0 END), 2) AS total_revenue,
    ROUND(AVG(CASE WHEN is_completed THEN distance_km END), 2)     AS avg_distance,
    ROUND(AVG(customer_rating), 2)                                 AS avg_cust_rating,
    ROUND(
        SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)::NUMERIC
        / COUNT(*) * 100, 2
    )                                                              AS completion_pct
FROM marts.fct_trips
GROUP BY vehicle_type
ORDER BY total_revenue DESC;


-- ============================================================
-- 4. DRIVER CANCELLATION ROOT CAUSE ANALYSIS
-- ============================================================
SELECT
    driver_cancel_reason,
    COUNT(*)                                                        AS occurrences,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2)             AS pct_of_driver_cancels,
    ROUND(AVG(fare_eur), 2)                                        AS avg_lost_fare,
    ROUND(SUM(fare_eur), 2)                                        AS total_lost_revenue
FROM marts.fct_trips
WHERE status = 'Driver Cancelled'
  AND driver_cancel_reason IS NOT NULL
GROUP BY driver_cancel_reason
ORDER BY occurrences DESC;


-- ============================================================
-- 5. PEAK DEMAND HOURS BY CITY (Heatmap data)
-- ============================================================
SELECT
    city,
    trip_hour,
    COUNT(*)                                                        AS trips,
    ROUND(AVG(fare_eur), 2)                                        AS avg_fare,
    ROUND(AVG(surge_multiplier), 2)                                AS avg_surge
FROM marts.fct_trips
WHERE is_completed = TRUE
GROUP BY city, trip_hour
ORDER BY city, trip_hour;


-- ============================================================
-- 6. DB DELAY IMPACT ON RIDESHARE DEMAND
-- Correlation: higher delays → higher demand
-- ============================================================
SELECT
    nearby_delay_category,
    COUNT(*)                                                        AS trip_count,
    ROUND(AVG(fare_eur), 2)                                        AS avg_fare,
    ROUND(AVG(surge_multiplier), 2)                                AS avg_surge,
    ROUND(
        SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)::NUMERIC
        / COUNT(*) * 100, 2
    )                                                              AS completion_pct
FROM marts.fct_trips
GROUP BY nearby_delay_category
ORDER BY
    CASE nearby_delay_category
        WHEN 'No Delay' THEN 1
        WHEN 'Minimal' THEN 2
        WHEN 'Minor' THEN 3
        WHEN 'Moderate' THEN 4
        WHEN 'Severe' THEN 5
    END;


-- ============================================================
-- 7. CITY PERFORMANCE RANKING
-- ============================================================
SELECT
    city,
    total_trips,
    completed_trips,
    total_revenue_eur,
    avg_fare_eur,
    completion_rate_pct,
    avg_customer_rating,
    RANK() OVER (ORDER BY total_revenue_eur DESC)                  AS revenue_rank,
    RANK() OVER (ORDER BY completion_rate_pct DESC)                AS completion_rank
FROM marts.agg_city_performance
ORDER BY revenue_rank;


-- ============================================================
-- 8. WEEKEND VS WEEKDAY ANALYSIS
-- ============================================================
SELECT
    CASE WHEN is_weekend THEN 'Weekend' ELSE 'Weekday' END         AS day_type,
    COUNT(*)                                                        AS total_trips,
    ROUND(AVG(fare_eur), 2)                                        AS avg_fare,
    ROUND(SUM(CASE WHEN is_completed THEN fare_eur ELSE 0 END), 2) AS total_revenue,
    ROUND(
        SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)::NUMERIC
        / COUNT(*) * 100, 2
    )                                                              AS completion_pct,
    ROUND(AVG(surge_multiplier), 2)                                AS avg_surge
FROM marts.fct_trips
GROUP BY is_weekend
ORDER BY day_type;


-- ============================================================
-- 9. PAYMENT METHOD DISTRIBUTION
-- ============================================================
SELECT
    payment_method,
    COUNT(*)                                                        AS total_transactions,
    ROUND(SUM(CASE WHEN is_completed THEN fare_eur ELSE 0 END), 2) AS total_revenue,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2)             AS pct_share
FROM marts.fct_trips
WHERE is_completed = TRUE
GROUP BY payment_method
ORDER BY total_revenue DESC;


-- ============================================================
-- 10. TOP 10 HIGHEST VALUE COMPLETED TRIPS
-- ============================================================
SELECT
    trip_id,
    trip_datetime,
    city,
    vehicle_type,
    distance_km,
    fare_eur,
    surge_multiplier,
    fare_eur * surge_multiplier                                    AS effective_fare,
    customer_rating
FROM marts.fct_trips
WHERE is_completed = TRUE
ORDER BY fare_eur DESC
LIMIT 10;


-- ============================================================
-- 11. INCOMPLETE TRIP REASON ANALYSIS
-- ============================================================
SELECT
    incomplete_reason,
    COUNT(*)                                                        AS occurrences,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2)             AS pct,
    ROUND(AVG(fare_eur), 2)                                        AS avg_lost_fare,
    ROUND(AVG(distance_km), 2)                                     AS avg_distance
FROM marts.fct_trips
WHERE status = 'Incomplete'
  AND incomplete_reason IS NOT NULL
GROUP BY incomplete_reason
ORDER BY occurrences DESC;


-- ============================================================
-- 12. RATING DISTRIBUTION BY VEHICLE TYPE
-- ============================================================
SELECT
    vehicle_type,
    ROUND(AVG(customer_rating), 2)                                 AS avg_customer_rating,
    ROUND(AVG(driver_rating), 2)                                   AS avg_driver_rating,
    ROUND(MIN(customer_rating), 2)                                 AS min_customer_rating,
    ROUND(MAX(customer_rating), 2)                                 AS max_customer_rating,
    COUNT(customer_rating)                                         AS rated_trips
FROM marts.fct_trips
WHERE is_completed = TRUE
GROUP BY vehicle_type
ORDER BY avg_customer_rating DESC;


-- ============================================================
-- 13. MONTHLY REVENUE TREND
-- ============================================================
SELECT
    DATE_TRUNC('month', trip_date)                                 AS month,
    COUNT(*)                                                       AS total_trips,
    SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)                  AS completed_trips,
    ROUND(SUM(CASE WHEN is_completed THEN fare_eur ELSE 0 END), 2) AS monthly_revenue,
    ROUND(AVG(CASE WHEN is_completed THEN fare_eur END), 2)        AS avg_fare,
    ROUND(
        SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)::NUMERIC
        / COUNT(*) * 100, 2
    )                                                              AS completion_rate
FROM marts.fct_trips
GROUP BY DATE_TRUNC('month', trip_date)
ORDER BY month;


-- ============================================================
-- 14. SURGE PRICING ANALYSIS
-- ============================================================
SELECT
    time_period,
    ROUND(AVG(surge_multiplier), 2)                                AS avg_surge,
    ROUND(MAX(surge_multiplier), 2)                                AS max_surge,
    COUNT(*)                                                       AS trips,
    ROUND(AVG(fare_eur), 2)                                        AS avg_fare
FROM marts.fct_trips
GROUP BY time_period
ORDER BY avg_surge DESC;


-- ============================================================
-- 15. DB ROUTE DELAY SEVERITY BREAKDOWN
-- ============================================================
SELECT
    route,
    train_type,
    COUNT(*)                                                        AS total_events,
    ROUND(AVG(delay_minutes), 1)                                   AS avg_delay_min,
    ROUND(MAX(delay_minutes), 1)                                   AS max_delay_min,
    SUM(CASE WHEN delay_category = 'Severe' THEN 1 ELSE 0 END)    AS severe_count,
    SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END)                   AS on_time_count,
    ROUND(
        SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END)::NUMERIC
        / COUNT(*) * 100, 2
    )                                                              AS on_time_pct
FROM staging.stg_db_delays
GROUP BY route, train_type
ORDER BY avg_delay_min DESC;


-- ============================================================
-- 16. DELAY CAUSE ANALYSIS
-- ============================================================
SELECT
    delay_cause,
    COUNT(*)                                                        AS occurrences,
    ROUND(AVG(delay_minutes), 1)                                   AS avg_delay_min,
    SUM(passengers_affected)                                       AS total_passengers_affected,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2)             AS pct_share
FROM staging.stg_db_delays
GROUP BY delay_cause
ORDER BY occurrences DESC;


-- ============================================================
-- 17. ROLLING 7-DAY REVENUE (Window Function)
-- ============================================================
WITH daily_revenue AS (
    SELECT
        trip_date,
        SUM(CASE WHEN is_completed THEN fare_eur ELSE 0 END)       AS daily_revenue,
        COUNT(CASE WHEN is_completed THEN 1 END)                   AS daily_trips
    FROM marts.fct_trips
    GROUP BY trip_date
)
SELECT
    trip_date,
    daily_revenue,
    daily_trips,
    ROUND(
        AVG(daily_revenue) OVER (
            ORDER BY trip_date
            ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
        ), 2
    )                                                              AS rolling_7d_avg_revenue,
    ROUND(
        SUM(daily_revenue) OVER (
            ORDER BY trip_date
            ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
        ), 2
    )                                                              AS rolling_7d_total_revenue
FROM daily_revenue
ORDER BY trip_date;


-- ============================================================
-- 18. CITY × VEHICLE TYPE REVENUE MATRIX (Cross-tab style)
-- ============================================================
SELECT
    city,
    ROUND(SUM(CASE WHEN vehicle_type = 'Economy' THEN fare_eur ELSE 0 END), 2)  AS economy_revenue,
    ROUND(SUM(CASE WHEN vehicle_type = 'Comfort' THEN fare_eur ELSE 0 END), 2)  AS comfort_revenue,
    ROUND(SUM(CASE WHEN vehicle_type = 'Premium' THEN fare_eur ELSE 0 END), 2)  AS premium_revenue,
    ROUND(SUM(CASE WHEN vehicle_type = 'XL' THEN fare_eur ELSE 0 END), 2)       AS xl_revenue,
    ROUND(SUM(fare_eur), 2)                                                      AS total_revenue
FROM marts.fct_trips
WHERE is_completed = TRUE
GROUP BY city
ORDER BY total_revenue DESC;


-- ============================================================
-- 19. DELAY IMPACT: QUANTIFY RIDESHARE DEMAND LIFT
-- ============================================================
WITH delay_buckets AS (
    SELECT
        trip_date,
        trip_hour,
        city,
        completed_trips,
        avg_db_delay_min,
        NTILE(4) OVER (ORDER BY avg_db_delay_min)                  AS delay_quartile
    FROM marts.agg_hourly_demand
)
SELECT
    delay_quartile,
    ROUND(MIN(avg_db_delay_min), 1)                                AS min_delay_min,
    ROUND(MAX(avg_db_delay_min), 1)                                AS max_delay_min,
    ROUND(AVG(completed_trips), 1)                                 AS avg_completed_trips,
    COUNT(*)                                                       AS observations
FROM delay_buckets
GROUP BY delay_quartile
ORDER BY delay_quartile;


-- ============================================================
-- 20. EXECUTIVE SUMMARY — SINGLE QUERY DASHBOARD
-- ============================================================
SELECT
    COUNT(*)                                                        AS total_trips,
    SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)                  AS completed_trips,
    ROUND(
        SUM(CASE WHEN is_completed THEN 1 ELSE 0 END)::NUMERIC
        / COUNT(*) * 100, 1
    )                                                              AS completion_rate_pct,
    ROUND(SUM(CASE WHEN is_completed THEN fare_eur ELSE 0 END), 2) AS total_revenue_eur,
    ROUND(AVG(CASE WHEN is_completed THEN fare_eur END), 2)        AS avg_fare_eur,
    ROUND(AVG(customer_rating), 2)                                 AS avg_customer_rating,
    ROUND(AVG(driver_rating), 2)                                   AS avg_driver_rating,
    SUM(CASE WHEN status = 'Driver Cancelled' THEN 1 ELSE 0 END)   AS driver_cancellations,
    SUM(CASE WHEN status = 'Customer Cancelled' THEN 1 ELSE 0 END) AS customer_cancellations,
    SUM(CASE WHEN status = 'Incomplete' THEN 1 ELSE 0 END)         AS incomplete_trips,
    ROUND(AVG(nearby_db_delay_min), 1)                             AS avg_nearby_delay_min
FROM marts.fct_trips;
