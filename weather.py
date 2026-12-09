import csv
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from math import isfinite

import requests


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
EARLIEST_YEAR = 1940

CSV_COLUMNS = (
    "date",
    "city",
    "temp_mean_c",
    "temp_max_c",
    "temp_min_c",
    "precipitation_mm",
)
DAILY_FIELDS = (
    "temperature_2m_mean",
    "temperature_2m_max",
    "temperature_2m_min",
    "precipitation_sum",
)


class WeatherError(Exception):
    """An error the selection page can show to the user."""


@dataclass(frozen=True)
class City:
    id: int
    label: str
    latitude: float
    longitude: float
    timezone: str


@dataclass(frozen=True)
class WeatherRow:
    date: date
    city: str
    temp_mean_c: float
    temp_max_c: float
    temp_min_c: float
    precipitation_mm: float


def fetch_json(url, params):
    response = requests.get(url, params=params, timeout=(4, 12))
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, dict) or data.get("error"):
        raise ValueError("Unexpected response from Open-Meteo")
    return data


def search_cities(query):
    try:
        data = fetch_json(GEOCODING_URL, {"name": query, "count": 6, "language": "en"})
        cities = []
        for place in data.get("results", []):
            label_parts = [place.get(key) for key in ("name", "admin1", "country")]
            label = ", ".join(dict.fromkeys(part for part in label_parts if part))
            cities.append(City(
                id=place["id"],
                label=label,
                latitude=place["latitude"],
                longitude=place["longitude"],
                timezone=place.get("timezone") or "auto",
            ))
        return cities
    except (requests.RequestException, KeyError, TypeError, ValueError) as exc:
        raise WeatherError("City search is unavailable. Try again in a moment.") from exc


def month_dates(year, month):
    days = monthrange(year, month)[1]
    return [date(year, month, day) for day in range(1, days + 1)]


def selected_month(year, month):
    try:
        dates = month_dates(int(year), int(month))
    except (TypeError, ValueError) as exc:
        raise WeatherError("Choose a valid month and year.") from exc

    if dates[0].year < EARLIEST_YEAR or dates[-1] >= date.today():
        raise WeatherError(f"Choose a completed month from {EARLIEST_YEAR} onward.")
    return dates


def weather_row(day, city, values):
    if not city or len(city) > 200 or city.startswith(("=", "+", "-", "@")):
        raise ValueError("Invalid city name")
    if any(character in city for character in "\r\n\t"):
        raise ValueError("Invalid city name")

    mean, high, low, precipitation = (float(value) for value in values)
    if not all(isfinite(value) for value in (mean, high, low, precipitation)):
        raise ValueError("Missing or invalid weather measurement")
    if not low <= mean <= high or precipitation < 0:
        raise ValueError("Invalid weather measurement")
    return WeatherRow(day, city, mean, high, low, precipitation)


def fetch_monthly_weather(city, dates):
    params = {
        "latitude": city.latitude,
        "longitude": city.longitude,
        "timezone": city.timezone,
        "start_date": dates[0].isoformat(),
        "end_date": dates[-1].isoformat(),
        "daily": ",".join(DAILY_FIELDS),
        "temperature_unit": "celsius",
        "precipitation_unit": "mm",
    }

    try:
        daily = fetch_json(ARCHIVE_URL, params)["daily"]
    except (requests.RequestException, KeyError, ValueError) as exc:
        raise WeatherError(f"Could not get weather for {city.label}. Try again shortly.") from exc

    try:
        if daily["time"] != [day.isoformat() for day in dates]:
            raise ValueError("The API returned a different date range")
        measurements = zip(*(daily[field] for field in DAILY_FIELDS), strict=True)
        return [weather_row(day, city.label, values)
                for day, values in zip(dates, measurements, strict=True)]
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise WeatherError(f"The archive returned incomplete weather data for {city.label}.") from exc


def write_weather_csv(file, rows):
    writer = csv.DictWriter(file, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    for row in rows:
        writer.writerow({column: getattr(row, column) for column in CSV_COLUMNS})
