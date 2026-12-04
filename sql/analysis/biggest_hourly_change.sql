-- Single biggest hour-over-hour temperature change (rise or drop) across all cities.
WITH changes AS (
    SELECT d.city, f.observed_at_utc, f.temperature_c,
           LAG(f.temperature_c) OVER w                   AS prev_temp_c,
           f.temperature_c - LAG(f.temperature_c) OVER w AS change_c
    FROM fct_weather_hourly AS f
    JOIN dim_city AS d USING (city_id)
    WHERE NOT f.is_forecast
    WINDOW w AS (PARTITION BY f.city_id ORDER BY f.observed_at_utc)
)
SELECT city, observed_at_utc, prev_temp_c, temperature_c, change_c
FROM changes
WHERE change_c IS NOT NULL
ORDER BY abs(change_c) DESC, observed_at_utc DESC
LIMIT 1;