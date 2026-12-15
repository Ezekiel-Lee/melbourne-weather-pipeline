from datetime import datetime, timedelta, timezone
import json
import pandas as pd
import requests

def fetch_melbourne_weather_data(days: int = 90) -> dict:
    """Open meteo weather data for Melbourne, Australia."""
    # Calculate the start and end dates for the weather data
    melbourne_tz = timezone(timedelta(hours=11)) # Melbourne is UTC+11 during daylight saving time
    end_date = (datetime.now(melbourne_tz).date() - timedelta(days=1)).date()
    start_date = end_date - timedelta(days=days -1)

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


def inspect_json(payload: dict) -> None:
    """returns the top-level keys of the JSON payload and a sample of the daily data."""
    print("=== JSON top-level keys ===")
    print(list(payload.keys()))

    daily = payload.get("daily", {})
    print("\n=== JSON daily sample (first 3 days) ===")
    sample = {k: v[:3] for k, v in daily.items() if isinstance(v, list)}
    print(json.dumps(sample, indent=2, ensure_ascii=False))


def to_weather_dataframe(payload: dict) -> pd.DataFrame:
    """Converts the daily data from the JSON payload to a well-structured pandas DataFrame."""
    daily = payload["daily"]
    df = pd.DataFrame(daily)

    # Convert the date column and sort
    df["date"] = pd.to_datetime(df["time"])
    df = df.drop(columns=["time"]).sort_values("date").reset_index(drop=True)

    # Create derived columns (temperature range, rain presence) for preliminary inspection
    df["temp_range"] = df["temperature_2m_max"] - df["temperature_2m_min"]
    df["has_rain"] = df["precipitation_sum"] > 0

    # Order the columns
    ordered_cols = [
        "date",
        "temperature_2m_min",
        "temperature_2m_max",
        "temperature_2m_mean",
        "temp_range",
        "precipitation_sum",
        "rain_sum",
        "has_rain",
        "wind_speed_10m_max",
        "weather_code",
    ]
    return df[ordered_cols]


if __name__ == "__main__":
    raw_json = fetch_melbourne_weather(days=90)

    # 1. JSON structure and sample inspection
    inspect_json(raw_json)

    # 2. DataFrame conversion and inspection
    df_weather = to_weather_dataframe(raw_json)

    print("\n=== DataFrame (shape & dtypes) ===")
    print(f"Rows/Columns: {df_weather.shape}")
    print(df_weather.dtypes)

    print("\n=== Missing Values Count ===")
    print(df_weather.isna().sum())

    print("\n=== Top 5 Rows ===")
    print(df_weather.head())