#  ClimaNest

> **Know your carbon footprint. Prepare for local climate risks. Act together.**

ClimaNest is a simple web app that helps everyday people understand their impact on the climate **and** stay safe from the climate's impact on them, all in one place.

---

## 👥 Team

**Group Name:** `Climate Sathi`

 Member Name  Role 
|---|-------------|------|
1 Dewamshi Basnet Team Lead 
2 Dewamshi Basnet coder
3 Suhani Shakya Researcher
4 Riya Rai Presenter 

---

##  The Problem

- Most people don't know how much CO₂ their daily habits create.
- Climate risks like heat, floods and air pollution are growing, but local warnings are hard to understand and rarely tell you *what to do*.
- Individual action feels small and lonely.

##  Our Solution

ClimaNest has **three connected features**:

| Feature | What it does |
|---------|--------------|
|  **Carbon Calculator** | Estimates your yearly CO₂ from commute, electricity, diet, flights and cooking fuel, then gives your **Top 5 personalized actions** with CO₂ and money saved. |
|  **Local Climate Risk** | Type any city to see live weather, a 7-day forecast and air quality. We score **Heat, Rain/Flood and Air Pollution** risk (Low / Medium / High) and give a short **preparedness checklist**. |
|  **Community Leaderboard** | Save your result with a nickname and see how you compare. The page shows total CO₂ saved and tree equivalents for the whole community. |

---

##  Key Features

-  Yearly CO₂ footprint with a **category breakdown** (Commute, Electricity, Diet, Flights, Cooking)
-  Comparison against the **global average (4,800 kg)** and a **sustainable target (2,000 kg)**
-  Rating: *Climate Champion*, *Below Average* or *Above Average*
-  **Tree equivalent**: how many trees it takes to absorb your footprint
-  **Top 5 ranked actions**, sorted by CO₂ saved, each with money saved and difficulty (Easy / Medium / High)
-  **Live data** from Open-Meteo (free, no API key needed)
- **Offline fallback**: if the internet is down, sample data is shown so the demo never breaks
-  Input validation and friendly error messages
-  Optional saving to the community (the user decides)

---

##  Tech Stack

| Part | Technology |
|------|------------|
| Backend | Python 3, Flask 3.1.0 |
| Database | SQLite (built into Python, no setup needed) |
| Frontend | HTML templates (Flask / Jinja2) |
| External APIs | Open-Meteo Geocoding, Weather and Air Quality (free, no key) |
| Other libraries | flask-cors 5.0.0, requests 2.32.3 |

---

##  Project Structure

```
ClimaNest/
├── app.py             # Flask server: page routes + JSON API routes + risk scoring
├── calculator.py      # Emission factors, input validation, footprint + action plan logic
├── database.py        # SQLite setup, saving results, community leaderboard queries
├── climanest.db       # SQLite database (auto-created on first run)
├── requirements.txt   # Python packages
├── README.md          # You are here
├── templates/         # HTML pages (index, calculator, risk, community)
└── static/            # CSS, JavaScript, images
```

---

##  How to Run (Step by Step)

**1. Make sure Python 3.8+ is installed**

```bash
python --version
```

**2. Download or clone the project and open the folder**

```bash
cd ClimaNest
```

**3. (Recommended) Create a virtual environment**

```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Mac / Linux
python3 -m venv venv
source venv/bin/activate
```

**4. Install the requirements**

```bash
pip install -r requirements.txt
```

**5. Start the app**

```bash
python app.py
```

**6. Open your browser**

```
http://127.0.0.1:5000
```

That's it! The database and starter leaderboard data are created automatically. ✅

---
##  Pages

| Page | URL | Purpose |
|------|-----|---------|
| Home | `/` | Project introduction |
| Calculator | `/calculator` | Calculate footprint and get the action plan |
| Climate Risk | `/risk` | Check local weather, AQI and risks |
| Community | `/community` | Leaderboard and community impact |

---

## 🔌 API Endpoints

### `POST /api/calculate`
Calculates the footprint, and saves it to the community if `save_to_community` is true.

**Example request**
```json
{
  "nickname": "Maya S.",
  "city": "Kathmandu",
  "commute_km": 10,
  "commute_mode": "bus",
  "electricity_kwh": 150,
  "diet_type": "vegetarian",
  "monthly_flights": 0,
  "cooking_fuel": "lpg",
  "save_to_community": true
}
```

| Field | Allowed values |
|-------|----------------|
| `commute_mode` | `walk_cycle`, `bus`, `motorbike`, `car`, `ev` |
| `diet_type` | `vegan`, `vegetarian`, `mixed`, `meat_heavy` |
| `cooking_fuel` | `biogas`, `electric`, `lpg`, `firewood` |
| `commute_km` | 0 – 500 (km per day) |
| `electricity_kwh` | 0 – 10,000 (kWh per month) |
| `monthly_flights` | 0 – 30 (flights or long trips per month) |

**Returns:** total CO₂, breakdown, benchmark, rating, tree equivalents, top 5 action plan, and total CO₂ and money savings.

### `GET /api/risk?city=Kathmandu`
Returns current weather, 7-day forecast, air quality, and the 3 risk assessments with checklists.

### `GET /api/community`
Returns the leaderboard (lowest footprints first, top 25) and community totals.

---

##  How It Works

### 1. Carbon Calculator (`calculator.py`)

All emission factors live in **one dictionary** (`EMISSION_FACTORS`), so they are easy to edit.

```
Commute     = daily km × 250 days × factor for the chosen mode
Electricity = monthly kWh × 12 × 0.475 kg/kWh
Diet        = fixed yearly value for the diet type
Flights     = monthly trips × 12 × 250 kg per trip
Cooking     = fixed yearly value for the fuel type
Total       = sum of all five categories
```

| Commute mode | kg CO₂ per km |
|--------------|---------------|
| Walk / Cycle | 0.000 |
| Electric Vehicle | 0.053 |
| Bus | 0.089 |
| Motorbike | 0.113 |
| Car | 0.192 |

**Action plan:** the app builds personalized actions from your answers (for example "Switch from car to bus 3 days a week"), adds a few universal habits, **ranks them by CO₂ saved**, and shows the **top 5**.

**1 tree = 21 kg CO₂ absorbed per year.**

### 2. Climate Risk (`app.py`)

1. City name → coordinates (Open-Meteo Geocoding)
2. Coordinates → weather, 7-day forecast and air quality
3. Values → risk levels:

| Risk | Medium | High |
|------|--------|------|
|  Heat | Peak ≥ 29 °C | Peak ≥ 35 °C |
|  Rain / Flood | ≥ 15 mm/day or ≥ 40 mm/week | ≥ 35 mm/day or ≥ 90 mm/week |
|  Air Pollution | US AQI ≥ 51 or PM2.5 ≥ 12.1 | US AQI ≥ 151 or PM2.5 ≥ 55.5 |

Medium and High risks come with a short checklist of safety steps.

### 3. Community (`database.py`)

- Uses **SQLite**: no server to install.
- The `calculations` table stores nickname, city, total CO₂, potential savings, trees saved, commute mode, diet type and date.
- If the table is empty, **5 starter entries** are added so the leaderboard looks alive on first run.

---

##  Important Notes

- All emission factors and cost figures are **simplified global estimates** for education and demo purposes. They are not exact scientific measurements.
- Risk levels are **guidance only**. Always follow official local weather and health alerts.
- Leaderboard entries are saved **only if the user chooses to**, and only a nickname and city are stored. No personal accounts are needed.

---

##  Future Improvements

- Country-specific emission factors (for example Nepal's hydropower-heavy grid)
- User accounts and progress tracking over time
- Weekly challenges and badges
- Nepali language support
- Mobile app and push alerts for high-risk weather days
- Flood and landslide risk for monsoon regions

---

##  Credits

- Weather, forecast and air quality data: [Open-Meteo](https://open-meteo.com/)
- Built with [Flask](https://flask.palletsprojects.com/) and [SQLite](https://www.sqlite.org/)

---

<p align="center"><b>Made with love  by <code>Climate Sathi</code></b></p>
