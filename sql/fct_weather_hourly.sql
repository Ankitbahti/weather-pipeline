-- Grain: one row per city per hour (observed_at_utc).
-- Many runs return the same hour; keep only the most recently extracted version.
CREATE OR REPLACE TABLE fct_weather_hourly AS
SELECT
    d.city_id,
    v.observed_at_utc,
    v.temperature_c,
    v.humidity_pct,
    v.precipitation_mm,
    v.wind_speed_kmh,
    v.is_forecast,
    v.extracted_at_utc
FROM weather_versions AS v
JOIN dim_city AS d USING (city)
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY v.city, v.observed_at_utc
    ORDER BY v.extracted_at_utc DESC
) = 1;