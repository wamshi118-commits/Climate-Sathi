"""
app.py
------
Main Flask server for ClimaNest.
Serves the HTML pages AND provides JSON API routes for:
  - /api/calculate  (POST) : calculates yearly CO2 + top 5 actions, saves to SQLite
  - /api/risk       (GET)  : fetches weather, 7-day forecast, AQI from Open-Meteo
                             (falls back gracefully to sample data if offline)
  - /api/community  (GET)  : returns leaderboard & total CO2 saved by community
"""

from datetime import datetime, timedelta
from flask import Flask, jsonify, render_template, request
from flask_cors import CORS
import requests

from calculator import calculate_footprint, validate_calculator_input
from database import get_community_summary, init_db, save_calculation

# Create the Flask web application
app = Flask(__name__)
CORS(app)

# Make sure the SQLite database and starter table exist on startup
init_db()

# Open-Meteo public endpoints (free, no API key required)
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

# Short timeout so the demo never hangs if Wi-Fi is slow or offline
API_TIMEOUT_SECONDS = 6


# ==============================================================================
# 1. PAGE ROUTES (Serve HTML Templates)
# ==============================================================================
@app.route("/")
def home_page():
    return render_template("index.html", active_page="home")


@app.route("/calculator")
def calculator_page():
    return render_template("calculator.html", active_page="calculator")


@app.route("/risk")
def risk_page():
    return render_template("risk.html", active_page="risk")


@app.route("/community")
def community_page():
    return render_template("community.html", active_page="community")


# ==============================================================================
# 2. CARBON CALCULATOR API
# ==============================================================================
@app.route("/api/calculate", methods=["POST"])
def api_calculate():
    data = request.get_json(silent=True)
    cleaned, error = validate_calculator_input(data)
    if error:
        return jsonify({"error": error}), 400

    result = calculate_footprint(cleaned)

    # Save to SQLite database so the community leaderboard updates right away
    saved_id = None
    if cleaned["save_to_community"]:
        try:
            saved_id = save_calculation(result)
            result["saved_to_community"] = True
            result["saved_id"] = saved_id
        except Exception:
            # Don't fail the user's calculation if the DB has a hiccup
            result["saved_to_community"] = False
            result["saved_id"] = None
    else:
        result["saved_to_community"] = False
        result["saved_id"] = None

    return jsonify(result), 200


# ==============================================================================
# 3. COMMUNITY & LEADERBOARD API
# ==============================================================================
@app.route("/api/community", methods=["GET"])
def api_community():
    try:
        summary = get_community_summary(limit=25)
        return jsonify(summary), 200
    except Exception:
        return jsonify({"error": "Could not load community data right now."}), 500


# ==============================================================================
# 4. LOCAL CLIMATE RISK HELPERS (Open-Meteo + Risk Scoring + Checklists)
# ==============================================================================
def weather_code_to_label(code):
    """Map WMO weather codes returned by Open-Meteo to friendly text & emoji."""
    mapping = {
        0: ("Clear sky", "☀️"),
        1: ("Mainly clear", "🌤️"),
        2: ("Partly cloudy", "⛅"),
        3: ("Overcast", "☁️"),
        45: ("Foggy", "🌫️"),
        48: ("Rime fog", "🌫️"),
        51: ("Light drizzle", "🌦️"),
        53: ("Moderate drizzle", "🌦️"),
        55: ("Heavy drizzle", "🌧️"),
        61: ("Light rain", "🌧️"),
        63: ("Moderate rain", "🌧️"),
        65: ("Heavy rain", "⛈️"),
        71: ("Light snow", "🌨️"),
        73: ("Moderate snow", "❄️"),
        75: ("Heavy snow", "❄️"),
        80: ("Rain showers", "🌦️"),
        81: ("Moderate showers", "🌧️"),
        82: ("Violent showers", "⛈️"),
        95: ("Thunderstorm", "⛈️"),
        96: ("Thunderstorm w/ hail", "⛈️"),
        99: ("Severe thunderstorm", "⛈️"),
    }
    return mapping.get(code, ("Mixed conditions", "🌡️"))


def build_risk_assessments(current_temp, max_7d_temp, total_7d_rain, max_daily_rain, us_aqi, pm25):
    """
    Evaluate Heat, Rain/Flood, and Air Pollution risk levels (Low / Medium / High)
    and attach a short preparedness checklist for any Medium or High risk.
    """
    # --- HEAT RISK ---
    peak_temp = max(current_temp, max_7d_temp)
    if peak_temp >= 35:
        heat_level = "High"
        heat_summary = f"Peak temperatures reach {peak_temp:.1f}°C — high heat-stress risk."
        heat_checklist = [
            "Stay hydrated and drink water regularly even before feeling thirsty.",
            "Avoid strenuous outdoor activity between 11:00 AM and 4:00 PM.",
            "Close blinds on sun-facing windows and check on elderly neighbors or pets.",
            "Keep a backup battery fan and know the nearest cool public building.",
        ]
    elif peak_temp >= 29:
        heat_level = "Medium"
        heat_summary = f"Warm highs near {peak_temp:.1f}°C expected this week."
        heat_checklist = [
            "Carry a reusable water bottle and wear breathable, light-colored clothing.",
            "Schedule exercise or outdoor errands for early morning or evening.",
            "Use fans and natural cross-ventilation before turning up the AC.",
        ]
    else:
        heat_level = "Low"
        heat_summary = f"Comfortable peak temperatures around {peak_temp:.1f}°C."
        heat_checklist = []

    # --- RAIN / FLOOD RISK ---
    if max_daily_rain >= 35 or total_7d_rain >= 90:
        rain_level = "High"
        rain_summary = f"Heavy rainfall forecast ({total_7d_rain:.0f} mm in 7 days; peak {max_daily_rain:.0f} mm/day)."
        rain_checklist = [
            "Clear leaves and debris from home drains, gutters, and street grates.",
            "Move electronics, documents, and valuables to higher shelves.",
            "Charge phones and keep a flashlight and drinking water kit ready.",
            "Never walk or drive through moving floodwater.",
        ]
    elif max_daily_rain >= 15 or total_7d_rain >= 40:
        rain_level = "Medium"
        rain_summary = f"Noticeable rain ahead ({total_7d_rain:.0f} mm over 7 days)."
        rain_checklist = [
            "Carry rain gear and allow extra travel time for slick roads.",
            "Check balcony or yard drains to prevent water pooling.",
            "Secure loose outdoor items against gusty storm winds.",
        ]
    else:
        rain_level = "Low"
        rain_summary = f"Light or minimal rain expected ({total_7d_rain:.0f} mm in 7 days)."
        rain_checklist = []

    # --- AIR POLLUTION RISK ---
    if us_aqi >= 151 or pm25 >= 55.5:
        air_level = "High"
        air_summary = f"Unhealthy air quality (AQI {round(us_aqi)}, PM2.5 {pm25:.1f} µg/m³)."
        air_checklist = [
            "Limit outdoor workouts and keep windows closed during peak haze hours.",
            "Wear a well-fitted N95/KN95 mask if you need to spend time outdoors.",
            "Run an indoor air purifier (or DIY box-fan filter) in main living rooms.",
            "Check local air alerts before commuting on foot or by bike.",
        ]
    elif us_aqi >= 51 or pm25 >= 12.1:
        air_level = "Medium"
        air_summary = f"Moderate air quality (AQI {round(us_aqi)}, PM2.5 {pm25:.1f} µg/m³)."
        air_checklist = [
            "Sensitive individuals (asthma, heart conditions) should pace outdoor exercise.",
            "Keep windows closed near busy roads during rush-hour traffic.",
            "Check daily AQI updates before long outdoor plans.",
        ]
    else:
        air_level = "Low"
        air_summary = f"Clean air quality (AQI {round(us_aqi)}, PM2.5 {pm25:.1f} µg/m³)."
        air_checklist = []

    return [
        {
            "id": "heat",
            "name": "Heat Stress",
            "icon": "🌡️",
            "level": heat_level,
            "metric": f"Peak {peak_temp:.1f}°C",
            "summary": heat_summary,
            "checklist": heat_checklist,
        },
        {
            "id": "rain",
            "name": "Rain & Flood",
            "icon": "🌧️",
            "level": rain_level,
            "metric": f"{total_7d_rain:.0f} mm / 7 days",
            "summary": rain_summary,
            "checklist": rain_checklist,
        },
        {
            "id": "air",
            "name": "Air Pollution",
            "icon": "💨",
            "level": air_level,
            "metric": f"AQI {round(us_aqi)} · PM2.5 {pm25:.1f}",
            "summary": air_summary,
            "checklist": air_checklist,
        },
    ]


def build_sample_risk_data(city_name):
    """
    Friendly fallback data returned ONLY when live Open-Meteo APIs cannot be
    reached (for example, offline venue Wi-Fi during a hackathon demo).
    """
    today = datetime.now()
    sample_days = [
        (0, 31.4, 21.8, 2.0, 20, 2),
        (1, 33.2, 22.5, 6.5, 45, 80),
        (2, 34.0, 23.1, 22.4, 80, 63),
        (3, 30.8, 21.4, 18.0, 75, 63),
        (4, 29.5, 20.6, 5.0, 35, 80),
        (5, 31.0, 21.0, 0.0, 10, 1),
        (6, 32.5, 21.9, 1.2, 15, 2),
    ]

    forecast = []
    for offset, tmax, tmin, precip, prob, wcode in sample_days:
        dt = today + timedelta(days=offset)
        label, icon = weather_code_to_label(wcode)
        forecast.append({
            "date": dt.strftime("%Y-%m-%d"),
            "day": "Today" if offset == 0 else dt.strftime("%a"),
            "temp_max": tmax,
            "temp_min": tmin,
            "precipitation_mm": precip,
            "precip_probability": prob,
            "condition": label,
            "icon": icon,
        })

    current_temp = 31.4
    us_aqi = 92
    pm25 = 31.8
    risks = build_risk_assessments(
        current_temp=current_temp,
        max_7d_temp=max(d["temp_max"] for d in forecast),
        total_7d_rain=sum(d["precipitation_mm"] for d in forecast),
        max_daily_rain=max(d["precipitation_mm"] for d in forecast),
        us_aqi=us_aqi,
        pm25=pm25,
    )

    return {
        "city": city_name.title(),
        "country": "Demo Fallback Data",
        "latitude": None,
        "longitude": None,
        "is_sample_data": True,
        "notice": "Live Open-Meteo API could not be reached right now, so sample demo data is shown to keep the preview working.",
        "current": {
            "temperature_c": current_temp,
            "humidity_pct": 68,
            "precipitation_mm": 0.4,
            "wind_kmh": 14.2,
            "condition": "Partly cloudy",
            "icon": "⛅",
        },
        "air_quality": {
            "us_aqi": us_aqi,
            "pm2_5": pm25,
            "pm10": 48.5,
        },
        "forecast": forecast,
        "risks": risks,
    }


# ==============================================================================
# 5. LOCAL CLIMATE RISK API
# ==============================================================================
@app.route("/api/risk", methods=["GET"])
def api_risk():
    city_query = request.args.get("city", "").strip()
    if not city_query:
        return jsonify({"error": "Please enter a city name to check local climate risks."}), 400
    if len(city_query) > 80:
        return jsonify({"error": "City name is too long. Please enter a shorter name."}), 400

    # Step 1: Geocode city name -> latitude & longitude
    try:
        geo_resp = requests.get(
            GEOCODING_URL,
            params={"name": city_query, "count": 1, "language": "en", "format": "json"},
            timeout=API_TIMEOUT_SECONDS,
        )
        geo_resp.raise_for_status()
        geo_json = geo_resp.json()
    except requests.RequestException:
        # Network or API outage -> return safe sample fallback
        return jsonify(build_sample_risk_data(city_query)), 200

    results = geo_json.get("results") or []
    if not results:
        return jsonify({
            "error": f"We couldn't find '{city_query}'. Try checking the spelling or using a nearby major city."
        }), 404

    place = results[0]
    lat = place["latitude"]
    lon = place["longitude"]
    resolved_city = place.get("name", city_query.title())
    country = place.get("country", "")
    admin1 = place.get("admin1", "")
    location_label = f"{admin1}, {country}".strip(", ") if admin1 else country

    # Step 2: Fetch current weather, 7-day forecast, and air quality
    try:
        weather_resp = requests.get(
            WEATHER_URL,
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "temperature_2m,relative_humidity_2m,precipitation,weather_code,wind_speed_10m",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max",
                "timezone": "auto",
                "forecast_days": 7,
            },
            timeout=API_TIMEOUT_SECONDS,
        )
        weather_resp.raise_for_status()
        w_data = weather_resp.json()

        air_resp = requests.get(
            AIR_QUALITY_URL,
            params={
                "latitude": lat,
                "longitude": lon,
                "current": "us_aqi,pm2_5,pm10",
                "timezone": "auto",
            },
            timeout=API_TIMEOUT_SECONDS,
        )
        air_resp.raise_for_status()
        a_data = air_resp.json()
    except requests.RequestException:
        return jsonify(build_sample_risk_data(resolved_city)), 200

    # Parse current conditions
    current_raw = w_data.get("current", {})
    current_temp = float(current_raw.get("temperature_2m", 0.0))
    current_label, current_icon = weather_code_to_label(int(current_raw.get("weather_code", 0)))

    # Parse 7-day daily forecast
    daily = w_data.get("daily", {})
    dates = daily.get("time", [])
    max_temps = daily.get("temperature_2m_max", [])
    min_temps = daily.get("temperature_2m_min", [])
    precips = daily.get("precipitation_sum", [])
    probs = daily.get("precipitation_probability_max", [])
    codes = daily.get("weather_code", [])

    forecast = []
    for i, date_str in enumerate(dates):
        try:
            dt = datetime.strptime(date_str, "%Y-%m-%d")
            day_name = "Today" if i == 0 else dt.strftime("%a")
        except ValueError:
            day_name = date_str
        label, icon = weather_code_to_label(int(codes[i]) if i < len(codes) and codes[i] is not None else 0)
        forecast.append({
            "date": date_str,
            "day": day_name,
            "temp_max": float(max_temps[i]) if i < len(max_temps) and max_temps[i] is not None else 0.0,
            "temp_min": float(min_temps[i]) if i < len(min_temps) and min_temps[i] is not None else 0.0,
            "precipitation_mm": float(precips[i]) if i < len(precips) and precips[i] is not None else 0.0,
            "precip_probability": int(probs[i]) if i < len(probs) and probs[i] is not None else 0,
            "condition": label,
            "icon": icon,
        })

    # Parse air quality values safely
    air_current = a_data.get("current", {})
    us_aqi = float(air_current.get("us_aqi") if air_current.get("us_aqi") is not None else 0.0)
    pm25 = float(air_current.get("pm2_5") if air_current.get("pm2_5") is not None else 0.0)
    pm10 = float(air_current.get("pm10") if air_current.get("pm10") is not None else 0.0)

    max_7d_temp = max((d["temp_max"] for d in forecast), default=current_temp)
    total_7d_rain = sum(d["precipitation_mm"] for d in forecast)
    max_daily_rain = max((d["precipitation_mm"] for d in forecast), default=0.0)

    risks = build_risk_assessments(
        current_temp=current_temp,
        max_7d_temp=max_7d_temp,
        total_7d_rain=total_7d_rain,
        max_daily_rain=max_daily_rain,
        us_aqi=us_aqi,
        pm25=pm25,
    )

    return jsonify({
        "city": resolved_city,
        "country": location_label,
        "latitude": round(lat, 3),
        "longitude": round(lon, 3),
        "is_sample_data": False,
        "notice": None,
        "current": {
            "temperature_c": round(current_temp, 1),
            "humidity_pct": round(float(current_raw.get("relative_humidity_2m", 0))),
            "precipitation_mm": round(float(current_raw.get("precipitation", 0.0)), 1),
            "wind_kmh": round(float(current_raw.get("wind_speed_10m", 0.0)), 1),
            "condition": current_label,
            "icon": current_icon,
        },
        "air_quality": {
            "us_aqi": round(us_aqi),
            "pm2_5": round(pm25, 1),
            "pm10": round(pm10, 1),
        },
        "forecast": forecast,
        "risks": risks,
    }), 200


if __name__ == "__main__":
    # Debug mode auto-reloads when you edit Python files during the hackathon
    app.run(host="127.0.0.1", port=5000, debug=True)
