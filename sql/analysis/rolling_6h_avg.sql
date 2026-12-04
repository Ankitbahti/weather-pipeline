-- 6-hour rolling average temperature per city (past hours; time-based window).
SELECT d.city, f.observed_at_utc, f.temperature_c,
       AVG(f.temperature_c) OVER w AS temp_6h_rolling_avg
FROM fct_weather_hourly AS f
JOIN dim_city AS d USING (city_id)
WHERE NOT f.is_forecast
WINDOW w AS (
    PARTITION BY f.city_id ORDER BY f.observed_at_utc
    RANGE BETWEEN INTERVAL 5 HOURS PRECEDING AND CURRENT ROW
)
ORDER BY d.city, f.observed_at_utc;