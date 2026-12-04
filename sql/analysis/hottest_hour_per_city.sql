-- Hottest past (non-forecast) hour for each city.
SELECT d.city, f.observed_at_utc, f.temperature_c
FROM fct_weather_hourly AS f
JOIN dim_city AS d USING (city_id)
WHERE NOT f.is_forecast
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY d.city ORDER BY f.temperature_c DESC, f.observed_at_utc DESC
) = 1
ORDER BY f.temperature_c DESC;