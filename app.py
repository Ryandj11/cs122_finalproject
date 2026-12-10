import csv
import os
import secrets
import time

from analysis import analyze_comparison
from charts import generate_charts
from calendar import month_name
from dataclasses import asdict, replace
from datetime import date, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile

from flask import Flask, Response, flash, redirect, render_template, request, session, url_for
from itsdangerous import BadSignature, URLSafeSerializer

from weather import (
    EARLIEST_YEAR,
    City,
    WeatherError,
    fetch_monthly_weather,
    search_cities,
    selected_month,
    write_weather_csv,
)


app = Flask(__name__)
app.secret_key = os.environ.get("WEATHERCOMPARE_SECRET_KEY") or secrets.token_hex(32)
city_tokens = URLSafeSerializer(app.secret_key, salt="city-selection")


def comparison_path():
    # Each browser session gets its own working CSV in Flask's instance folder.
    if "comparison_id" not in session:
        session["comparison_id"] = secrets.token_hex(16)
    return Path(app.instance_path) / "comparisons" / f"{session['comparison_id']}.csv"


def current_comparison():
    try:
        with comparison_path().open(encoding="utf-8", newline="") as file:
            return list(csv.DictReader(file))
    except FileNotFoundError:
        return []


def save_comparison(rows):
    path = comparison_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", newline="",
                            delete=False) as file:
        temporary_path = Path(file.name)
        try:
            write_weather_csv(file, rows)
            file.close()
            temporary_path.replace(path)
        finally:
            temporary_path.unlink(missing_ok=True)


def selected_city(token):
    if not token:
        return None
    try:
        return City(**city_tokens.loads(token))
    except BadSignature:
        return None


def selection_page(tokens=None, year=None, month=None, error=None, status=200):
    rows = current_comparison()
    last_month = date.today().replace(day=1) - timedelta(days=1)
    comparison_month = date.fromisoformat(rows[0]["date"]) if rows else last_month
    cities = list(dict.fromkeys(row["city"] for row in rows))

    if tokens is None:
        tokens = session.get("city_tokens", ["", ""])
    inputs = []
    for token in tokens:
        city = selected_city(token)
        inputs.append({"token": token if city else "", "label": city.label if city else ""})

    return render_template(
        "index.html",
        city_inputs=inputs,
        year=year if year is not None else str(comparison_month.year),
        month=month if month is not None else str(comparison_month.month),
        years=range(last_month.year, EARLIEST_YEAR - 1, -1),
        months=list(enumerate(month_name))[1:],
        comparison_cities=cities,
        comparison_month=f"{month_name[comparison_month.month]} {comparison_month.year}",
        row_count=len(rows),
        error=error,
    ), status


@app.get("/")
def index():
    return selection_page()


@app.get("/cities")
def cities():
    query = request.args.get("q", "").strip()
    if not 2 <= len(query) <= 100:
        return {"cities": []}

    try:
        matches = search_cities(query)
    except WeatherError as exc:
        return {"error": str(exc)}, 502

    return {"cities": [
        {"label": city.label, "token": city_tokens.dumps(asdict(city))}
        for city in matches
    ]}


@app.post("/weather")
def get_weather():
    tokens = [request.form.get("city_a", ""), request.form.get("city_b", "")]
    first, second = (selected_city(token) for token in tokens)
    year = request.form.get("year", "")
    month = request.form.get("month", "")

    try:
        if first is None or second is None:
            raise WeatherError("Choose both cities from the search results.")
        if first.id == second.id:
            raise WeatherError("Choose two different cities.")
        dates = selected_month(year, month)
    except WeatherError as exc:
        return selection_page(tokens, year, month, error=str(exc), status=400)

    if first.label == second.label:
        first = replace(first, label=f"{first.label} ({first.latitude}, {first.longitude})")
        second = replace(second, label=f"{second.label} ({second.latitude}, {second.longitude})")

    try:
        rows = fetch_monthly_weather(first, dates) + fetch_monthly_weather(second, dates)
    except WeatherError as exc:
        return selection_page(tokens, year, month, error=str(exc), status=502)

    save_comparison(rows)
    session["city_tokens"] = tokens
    flash("Weather data is ready to save.")
    return redirect(url_for("index"), code=303)


@app.get("/download")
def download_csv():
    try:
        with comparison_path().open(encoding="utf-8", newline="") as file:
            first_row = next(csv.DictReader(file))
            month = first_row["date"][:7]
            file.seek(0)
            data = file.read()
    except (FileNotFoundError, StopIteration):
        return selection_page(error="Get weather data before downloading a CSV.", status=404)

    filename = f"weathercompare-{month}.csv"
    return Response(data, mimetype="text/csv", headers={
        "Content-Disposition": f'attachment; filename="{filename}"',
        "Cache-Control": "no-store",
    })

@app.get("/results")
def results():
    rows = current_comparison()
    if not rows:
        flash("Get weather data before viewing results.")
        return redirect(url_for("index"), code=303)

    analysis_data = analyze_comparison(rows)
    if analysis_data is None:
        flash("Could not analyze the current weather data. Try fetching again.")
        return redirect(url_for("index"), code=303)

    comparison_id = session.get("comparison_id", "default")
    charts_dir = Path(app.static_folder) / "charts" / comparison_id
    chart_files = generate_charts(analysis_data, charts_dir, file_prefix="weather")
    cache_bust = int(time.time())

    return render_template(
        "results.html",
        period_label=analysis_data["period_label"],
        cities=analysis_data["cities"],
        city_stats=analysis_data["city_stats"],
        temp_chart_url=url_for(
            "static",
            filename=f"charts/{comparison_id}/{chart_files['temp_chart_filename']}",
            v=cache_bust,
        ),
        precip_chart_url=url_for(
            "static",
            filename=f"charts/{comparison_id}/{chart_files['precip_chart_filename']}",
            v=cache_bust,
        ),
    )
