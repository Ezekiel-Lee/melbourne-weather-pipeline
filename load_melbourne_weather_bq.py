from datetime import datetime, timedelta, timezone
import os
from google.cloud import bigquery
import pandas as pd
import requests

PROJECT_ID = os.getenv("GCP_PROJECT_ID", "melbourne-weather-pipeline")
DATASET_ID = os.getenv("BQ_DATASET_ID", "raw")
TABLE_ID = os.getenv("BQ_TABLE_ID", "melbourne_daily_weather")
LOCATION = os.getenv("BQ_LOCATION", "australia-southeast2")


def fetch_melbourne_weather(days: int = 90) -> dict:
    """Bring melbourne weather data from Open-Meteo Archive API"""
    melbourne_tz = timezone(timedelta(hours=11))
    end_date = (datetime.now(melbourne_tz) - timedelta(days=1)).date()
    start_date = end_date - timedelta(days=days - 1)

    url = "https://archive-api.open-meteo.com/v1/archive"
    params = {
        "latitude": -37.8136,
        "longitude": 144.9631,
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "timezone": "Australia/Melbourne",
        "daily": [
            "temperature_2m_max",
            "temperature_2m_min",
            "temperature_2m_mean",
            "precipitation_sum",
            "rain_sum",
            "wind_speed_10m_max",
            "weather_code",
        ],
    }
    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def clean_weather_dataframe(payload: dict) -> pd.DataFrame:
    """Clean and transform the raw weather data into a structured DataFrame suitable for BigQuery ingestion."""
    daily = payload["daily"]
    df = pd.DataFrame(daily)

    df["date"] = pd.to_datetime(df["time"]).dt.date
    df = df.drop(columns=["time"]).sort_values("date").reset_index(drop=True)
    df = df.drop_duplicates(subset=["date"], keep="last")

    df["temp_range"] = df["temperature_2m_max"] - df["temperature_2m_min"]
    df["has_rain"] = df["precipitation_sum"].fillna(0) > 0
    df["location_name"] = "Melbourne"
    df["ingested_at"] = datetime.now(timezone.utc)
    df["weather_code"] = df["weather_code"].astype("Int64")

    ordered_cols = [
        "date",
        "location_name",
        "temperature_2m_min",
        "temperature_2m_max",
        "temperature_2m_mean",
        "temp_range",
        "precipitation_sum",
        "rain_sum",
        "has_rain",
        "wind_speed_10m_max",
        "weather_code",
        "ingested_at",
    ]
    return df[ordered_cols]


def ensure_target_table(client: bigquery.Client, full_table_id: str) -> None:
    """Ensure the target raw table exists with date partitioning."""
    schema = [
        bigquery.SchemaField("date", "DATE", mode="REQUIRED"),
        bigquery.SchemaField("location_name", "STRING", mode="REQUIRED"),
        bigquery.SchemaField("temperature_2m_min", "FLOAT64"),
        bigquery.SchemaField("temperature_2m_max", "FLOAT64"),
        bigquery.SchemaField("temperature_2m_mean", "FLOAT64"),
        bigquery.SchemaField("temp_range", "FLOAT64"),
        bigquery.SchemaField("precipitation_sum", "FLOAT64"),
        bigquery.SchemaField("rain_sum", "FLOAT64"),
        bigquery.SchemaField("has_rain", "BOOLEAN"),
        bigquery.SchemaField("wind_speed_10m_max", "FLOAT64"),
        bigquery.SchemaField("weather_code", "INT64"),
        bigquery.SchemaField("ingested_at", "TIMESTAMP", mode="REQUIRED"),
    ]
    table = bigquery.Table(full_table_id, schema=schema)
    table.time_partitioning = bigquery.TimePartitioning(
        type_=bigquery.TimePartitioningType.DAY,
        field="date",
    )
    client.create_table(table, exists_ok=True)


def load_truncate_raw_table(
    client: bigquery.Client,
    df: pd.DataFrame,
    target_table_id: str,
) -> None:
    """Directly overwrite the target raw table using WRITE_TRUNCATE without DML MERGE."""
    if df.empty:
        print("No data to load.")
        return

    job_config = bigquery.LoadJobConfig(
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        autodetect=False,
    )

    load_job = client.load_table_from_dataframe(
        df,
        target_table_id,
        job_config=job_config,
    )
    load_job.result()

    table = client.get_table(target_table_id)
    print(f"WRITE_TRUNCATE completed: {target_table_id} (rows: {table.num_rows})")


if __name__ == "__main__":
    bq_client = bigquery.Client(project=PROJECT_ID, location=LOCATION)
    target_table = f"{PROJECT_ID}.{DATASET_ID}.{TABLE_ID}"

    raw_payload = fetch_melbourne_weather(days=90)
    cleaned_df = clean_weather_dataframe(raw_payload)

    ensure_target_table(bq_client, target_table)
    load_truncate_raw_table(bq_client, cleaned_df, target_table)