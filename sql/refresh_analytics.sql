CREATE SCHEMA IF NOT EXISTS `{project_id}.analytics`
OPTIONS(location="australia-southeast2");

CREATE OR REPLACE TABLE `{project_id}.analytics.dim_date`
PARTITION BY calendar_date AS
SELECT DISTINCT
  date AS calendar_date,
  EXTRACT(YEAR FROM date) AS year,
  EXTRACT(QUARTER FROM date) AS quarter,
  EXTRACT(MONTH FROM date) AS month,
  FORMAT_DATE('%B', date) AS month_name,
  EXTRACT(DAY FROM date) AS day_of_month,
  EXTRACT(DAYOFWEEK FROM date) AS day_of_week_sun_1,
  FORMAT_DATE('%A', date) AS day_name,
  CASE WHEN EXTRACT(DAYOFWEEK FROM date) IN (1, 7) THEN TRUE ELSE FALSE END AS is_weekend,
  CASE
    WHEN EXTRACT(MONTH FROM date) IN (12, 1, 2) THEN 'Summer'
    WHEN EXTRACT(MONTH FROM date) IN (3, 4, 5) THEN 'Autumn'
    WHEN EXTRACT(MONTH FROM date) IN (6, 7, 8) THEN 'Winter'
    ELSE 'Spring'
  END AS season_au
FROM `{project_id}.raw.melbourne_daily_weather`;

CREATE OR REPLACE TABLE `{project_id}.analytics.fact_daily_weather`
PARTITION BY date
CLUSTER BY location_name, has_rain AS
SELECT
  date,
  location_name,
  temperature_2m_min,
  temperature_2m_max,
  temperature_2m_mean,
  temp_range,
  precipitation_sum,
  rain_sum,
  has_rain,
  wind_speed_10m_max,
  weather_code,
  ingested_at
FROM `{project_id}.raw.melbourne_daily_weather`;
