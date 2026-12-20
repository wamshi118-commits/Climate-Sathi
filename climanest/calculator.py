"""
calculator.py
-------------
Holds all carbon emission factors in ONE easy-to-edit config dictionary,
calculates a user's estimated yearly CO2 footprint (in kg), and generates
the top 5 personalized, rule-based climate actions.

NOTE: All emission factors and money-saving figures are simplified
global ESTIMATES designed for educational and hackathon demo purposes.
"""

# ==============================================================================
# 1. EMISSION FACTORS CONFIGURATION (Edit these numbers anytime!)
# ==============================================================================
EMISSION_FACTORS = {
    # Daily commute emissions: kg CO2 emitted per kilometer traveled
    "commute_kg_per_km": {
        "walk_cycle": 0.0,     # Zero direct tailpipe emissions
        "bus": 0.089,          # Shared city bus (per passenger-km)
        "motorbike": 0.113,    # Average petrol motorbike
        "car": 0.192,          # Average petrol passenger car (solo driver)
        "ev": 0.053,           # Electric vehicle (depends on local power grid)
    },
    # Commute days per year (5 days/week x 50 working weeks)
    "commute_days_per_year": 250,

    # Electricity emissions: kg CO2 per kWh (rough global grid average)
    "electricity_kg_per_kwh": 0.475,

    # Diet emissions: estimated kg CO2 per year for one person
    "diet_kg_per_year": {
        "vegan": 1050.0,       # Plant-based diet
        "vegetarian": 1400.0,  # Plant-based plus dairy/eggs
        "mixed": 2000.0,       # Balanced mix of meat and vegetables
        "meat_heavy": 2900.0,  # Frequent red meat / beef consumption
    },

    # Flights or long-distance trips: kg CO2 per round trip (short/medium haul)
    "flight_kg_per_trip": 250.0,

    # Cooking fuel emissions: estimated kg CO2 per year (household share)
    "cooking_fuel_kg_per_year": {
        "biogas": 120.0,       # Renewable biogas from organic waste
        "electric": 280.0,     # Electric induction or coil stove
        "lpg": 450.0,          # Liquefied petroleum gas (LPG) cylinder
        "firewood": 900.0,     # Traditional firewood burning
    },

    # Helpful benchmarks & conversion factors (all approximate estimates)
    "average_person_kg_per_year": 4800.0,     # Approximate global average
    "sustainable_target_kg_per_year": 2000.0, # Low-carbon climate target
    "tree_co2_kg_per_year": 21.0,             # CO2 absorbed by 1 mature tree/yr

    # Rough USD cost estimates used to calculate yearly money savings
    "estimated_costs_usd": {
        "commute_per_km": {
            "walk_cycle": 0.0,
            "ev": 0.05,
            "bus": 0.06,
            "motorbike": 0.09,
            "car": 0.22,
        },
        "electricity_per_kwh": 0.15,
        "avg_flight_trip": 180.0,
        "cooking_per_year": {
            "biogas": 90.0,
            "electric": 180.0,
            "lpg": 240.0,
            "firewood": 150.0,
        },
        # Approximate yearly grocery savings when reducing meat consumption
        "diet_shift_savings": {
            "meat_heavy_to_mixed": 420.0,
            "mixed_to_vegetarian": 280.0,
            "vegetarian_to_vegan": 150.0,
        },
    },
}

# Friendly display names for dropdown values
COMMUTE_LABELS = {
    "walk_cycle": "Walk / Cycle",
    "bus": "Bus / Public Transit",
    "motorbike": "Motorbike",
    "car": "Car (Petrol/Diesel)",
    "ev": "Electric Vehicle",
}

DIET_LABELS = {
    "vegan": "Vegan",
    "vegetarian": "Vegetarian",
    "mixed": "Mixed",
    "meat_heavy": "Meat-Heavy",
}

FUEL_LABELS = {
    "lpg": "LPG",
    "electric": "Electric",
    "firewood": "Firewood",
    "biogas": "Biogas",
}


# ==============================================================================
# 2. INPUT VALIDATION
# ==============================================================================
def validate_calculator_input(data):
    """
    Validates raw JSON input from the frontend form.
    Returns (cleaned_dict, error_message). If valid, error_message is None.
    """
    if not isinstance(data, dict):
        return None, "Invalid request format. Please submit the form again."

    # Optional nickname/city for saving to the community leaderboard
    nickname = str(data.get("nickname", "")).strip()
    city = str(data.get("city", "")).strip()

    if len(nickname) > 40:
        return None, "Nickname must be 40 characters or fewer."
    if len(city) > 60:
        return None, "City name must be 60 characters or fewer."

    # Numeric validation helper
    def parse_number(field, label, min_val, max_val):
        raw = data.get(field)
        if raw is None or str(raw).strip() == "":
            raise ValueError(f"Please enter a value for {label}.")
        try:
            value = float(raw)
        except (TypeError, ValueError):
            raise ValueError(f"{label} must be a valid number.")
        if value < min_val or value > max_val:
            raise ValueError(f"{label} must be between {min_val:g} and {max_val:g}.")
        return value

    try:
        commute_km = parse_number("commute_km", "daily commute distance", 0, 500)
        electricity_kwh = parse_number("electricity_kwh", "monthly electricity use", 0, 10000)
        monthly_flights = parse_number("monthly_flights", "monthly flights or long trips", 0, 30)
    except ValueError as err:
        return None, str(err)

    commute_mode = str(data.get("commute_mode", "")).strip().lower()
    diet_type = str(data.get("diet_type", "")).strip().lower()
    cooking_fuel = str(data.get("cooking_fuel", "")).strip().lower()

    if commute_mode not in EMISSION_FACTORS["commute_kg_per_km"]:
        return None, "Please select a valid commute mode."
    if diet_type not in EMISSION_FACTORS["diet_kg_per_year"]:
        return None, "Please select a valid diet type."
    if cooking_fuel not in EMISSION_FACTORS["cooking_fuel_kg_per_year"]:
        return None, "Please select a valid cooking fuel."

    cleaned = {
        "nickname": nickname or "Anonymous Eco-Hero",
        "city": city or "Not specified",
        "commute_km": commute_km,
        "commute_mode": commute_mode,
        "electricity_kwh": electricity_kwh,
        "diet_type": diet_type,
        "monthly_flights": monthly_flights,
        "cooking_fuel": cooking_fuel,
        "save_to_community": bool(data.get("save_to_community", True)),
    }
    return cleaned, None


# ==============================================================================
# 3. FOOTPRINT CALCULATION
# ==============================================================================
def calculate_footprint(cleaned):
    """
    Calculates yearly CO2 (kg) by category, total CO2, benchmark comparison,
    tree equivalents, and the top 5 ranked action recommendations.
    """
    f = EMISSION_FACTORS

    # Yearly commute CO2 = daily km * commute days/year * factor for chosen mode
    commute_yearly_km = cleaned["commute_km"] * f["commute_days_per_year"]
    commute_co2 = commute_yearly_km * f["commute_kg_per_km"][cleaned["commute_mode"]]

    # Yearly electricity CO2 = monthly kWh * 12 * grid factor
    electricity_yearly_kwh = cleaned["electricity_kwh"] * 12
    electricity_co2 = electricity_yearly_kwh * f["electricity_kg_per_kwh"]

    # Yearly diet CO2 = flat annual estimate by diet choice
    diet_co2 = f["diet_kg_per_year"][cleaned["diet_type"]]

    # Yearly flights/long trips CO2 = monthly trips * 12 * per-trip factor
    yearly_flights = cleaned["monthly_flights"] * 12
    flights_co2 = yearly_flights * f["flight_kg_per_trip"]

    # Yearly cooking fuel CO2 = flat annual estimate by fuel type
    cooking_co2 = f["cooking_fuel_kg_per_year"][cleaned["cooking_fuel"]]

    breakdown = {
        "Commute": round(commute_co2, 1),
        "Electricity": round(electricity_co2, 1),
        "Diet": round(diet_co2, 1),
        "Flights & Trips": round(flights_co2, 1),
        "Cooking Fuel": round(cooking_co2, 1),
    }

    total_co2 = round(sum(breakdown.values()), 1)
    avg_benchmark = f["average_person_kg_per_year"]
    target_benchmark = f["sustainable_target_kg_per_year"]
    diff_vs_avg = round(total_co2 - avg_benchmark, 1)
    pct_vs_avg = round(((total_co2 - avg_benchmark) / avg_benchmark) * 100, 1)

    if total_co2 <= target_benchmark:
        rating = "Climate Champion"
        rating_color = "low"
        rating_summary = "Your estimated footprint is at or below the sustainable target!"
    elif total_co2 <= avg_benchmark:
        rating = "Below Average"
        rating_color = "medium"
        rating_summary = "Nice work! You emit less than the global average, with room to shrink further."
    else:
        rating = "Above Average"
        rating_color = "high"
        rating_summary = "Great opportunity! Your top 5 actions below can dramatically lower your impact."

    # Generate personalized top 5 ranked action plan
    actions = generate_action_plan(cleaned, breakdown)
    total_potential_savings = round(sum(a["co2_saved_kg"] for a in actions), 1)
    total_money_savings = round(sum(a["money_saved_usd"] for a in actions), 0)

    tree_factor = f["tree_co2_kg_per_year"]
    footprint_trees = max(1, round(total_co2 / tree_factor))
    savings_trees = round(total_potential_savings / tree_factor, 1)

    return {
        "is_estimate": True,
        "nickname": cleaned["nickname"],
        "city": cleaned["city"],
        "total_co2_kg": total_co2,
        "breakdown": breakdown,
        "benchmark": {
            "average_person_kg": avg_benchmark,
            "sustainable_target_kg": target_benchmark,
            "difference_kg": diff_vs_avg,
            "percent_vs_average": pct_vs_avg,
            "rating": rating,
            "rating_color": rating_color,
            "rating_summary": rating_summary,
        },
        "trees_equivalent": {
            "to_offset_footprint": footprint_trees,
            "saved_by_action_plan": savings_trees,
            "kg_per_tree_per_year": tree_factor,
        },
        "action_plan": actions,
        "total_potential_savings_kg": total_potential_savings,
        "total_money_savings_usd": int(total_money_savings),
        "inputs_summary": {
            "commute_km": cleaned["commute_km"],
            "commute_mode_label": COMMUTE_LABELS[cleaned["commute_mode"]],
            "electricity_kwh": cleaned["electricity_kwh"],
            "diet_label": DIET_LABELS[cleaned["diet_type"]],
            "monthly_flights": cleaned["monthly_flights"],
            "cooking_fuel_label": FUEL_LABELS[cleaned["cooking_fuel"]],
        },
    }


# ==============================================================================
# 4. RULE-BASED ACTION PLAN GENERATOR (Top 5 Ranked by CO2 Saved)
# ==============================================================================
def generate_action_plan(cleaned, breakdown):
    """
    Creates candidate eco-actions tailored to the user's exact inputs,
    estimates CO2 (kg/yr) and money saved (USD/yr) for each, then returns
    the TOP 5 ranked from highest CO2 savings to lowest.
    """
    f = EMISSION_FACTORS
    costs = f["estimated_costs_usd"]
    commute_costs = costs["commute_per_km"]
    commute_factors = f["commute_kg_per_km"]
    diet_costs = costs["diet_shift_savings"]
    fuel_costs = costs["cooking_per_year"]

    candidates = []

    def add_action(title, description, category, co2_saved, money_saved, difficulty):
        if co2_saved > 0:
            candidates.append({
                "title": title,
                "description": description,
                "category": category,
                "co2_saved_kg": round(co2_saved, 1),
                "money_saved_usd": round(max(0, money_saved), 0),
                "difficulty": difficulty,
            })

    mode = cleaned["commute_mode"]
    daily_km = cleaned["commute_km"]
    yearly_km = daily_km * f["commute_days_per_year"]
    elec_kwh_year = cleaned["electricity_kwh"] * 12
    diet = cleaned["diet_type"]
    yearly_flights = cleaned["monthly_flights"] * 12
    fuel = cleaned["cooking_fuel"]

    # --- COMMUTE ACTIONS ---
    if mode == "car" and daily_km > 0:
        # 3 days out of 5 switched from car to bus
        ratio = 3 / 5
        co2_diff = yearly_km * ratio * (commute_factors["car"] - commute_factors["bus"])
        usd_diff = yearly_km * ratio * (commute_costs["car"] - commute_costs["bus"])
        add_action(
            "Switch from car to bus 3 days a week",
            f"Taking the bus for 60% of your {daily_km:g} km daily commute cuts solo driving emissions sharply.",
            "Commute",
            co2_diff,
            usd_diff,
            "Medium",
        )
        if daily_km <= 12:
            # 2 days/week walking or cycling
            bike_ratio = 2 / 5
            add_action(
                "Walk or cycle 2 days a week",
                "Swapping short car trips for active transport improves health and saves fuel immediately.",
                "Commute",
                yearly_km * bike_ratio * commute_factors["car"],
                yearly_km * bike_ratio * commute_costs["car"],
                "Easy",
            )
        else:
            # Remote work / carpool 1 day per week
            add_action(
                "Carpool or work remotely 1 day a week",
                "Cutting one solo driving day each week trims 20% of your annual commute footprint.",
                "Commute",
                breakdown["Commute"] * 0.20,
                yearly_km * 0.20 * commute_costs["car"],
                "Easy",
            )

    elif mode == "motorbike" and daily_km > 0:
        ratio = 3 / 5
        co2_diff = yearly_km * ratio * (commute_factors["motorbike"] - commute_factors["bus"])
        usd_diff = yearly_km * ratio * (commute_costs["motorbike"] - commute_costs["bus"])
        add_action(
            "Take the bus instead of your motorbike 3 days a week",
            "Sharing transit cuts tailpipe exhaust and keeps you safer in heavy traffic.",
            "Commute",
            co2_diff,
            usd_diff,
            "Medium",
        )
        if daily_km <= 10:
            add_action(
                "Cycle or walk 2 days a week",
                "Replacing two weekly motorbike commutes eliminates emissions on those days.",
                "Commute",
                yearly_km * 0.40 * commute_factors["motorbike"],
                yearly_km * 0.40 * commute_costs["motorbike"],
                "Easy",
            )

    elif mode == "bus" and daily_km > 0:
        if daily_km <= 10:
            add_action(
                "Walk or cycle 2 days a week instead of the bus",
                "Active commuting on mild weather days drops your transport footprint even lower.",
                "Commute",
                yearly_km * 0.40 * commute_factors["bus"],
                yearly_km * 0.40 * commute_costs["bus"],
                "Easy",
            )
        else:
            add_action(
                "Combine errands or work remotely 1 day a week",
                "Trimming one round trip per week saves time, transit fares, and CO2.",
                "Commute",
                breakdown["Commute"] * 0.20,
                yearly_km * 0.20 * commute_costs["bus"],
                "Easy",
            )

    elif mode == "ev" and daily_km > 0:
        add_action(
            "Charge your EV with solar or a green energy plan",
            "Clean electricity cuts roughly half of the remaining grid emissions from EV charging.",
            "Commute",
            breakdown["Commute"] * 0.50,
            60,
            "Medium",
        )

    # --- ELECTRICITY ACTIONS ---
    if cleaned["electricity_kwh"] > 0:
        # Realistic 20% home efficiency win (LEDs, unplugging standby loads, fan vs AC)
        add_action(
            "Cut home electricity use by 20%",
            "Switch to LED bulbs, unplug standby chargers, and adjust AC/heating by 2°C.",
            "Electricity",
            breakdown["Electricity"] * 0.20,
            elec_kwh_year * 0.20 * costs["electricity_per_kwh"],
            "Easy",
        )
    if cleaned["electricity_kwh"] >= 180:
        # Solar or community renewable tariff covering 40% of usage
        add_action(
            "Switch 40% of power to rooftop or community solar",
            "Renewable electricity sharply shrinks the largest household utility source of CO2.",
            "Electricity",
            breakdown["Electricity"] * 0.40,
            elec_kwh_year * 0.15 * costs["electricity_per_kwh"],
            "High",
        )

    # --- DIET ACTIONS ---
    if diet == "meat_heavy":
        add_action(
            "Move from a meat-heavy to a mixed diet",
            "Replacing beef and lamb with beans, lentils, or poultry a few times a week saves big.",
            "Diet",
            f["diet_kg_per_year"]["meat_heavy"] - f["diet_kg_per_year"]["mixed"],
            diet_costs["meat_heavy_to_mixed"],
            "Medium",
        )
        add_action(
            "Try 2 plant-based days each week",
            "A simple 'Meatless Monday & Thursday' habit builds lasting low-carbon meals.",
            "Diet",
            (f["diet_kg_per_year"]["meat_heavy"] - f["diet_kg_per_year"]["vegetarian"]) * (2 / 7),
            diet_costs["meat_heavy_to_mixed"] * 0.4,
            "Easy",
        )
    elif diet == "mixed":
        add_action(
            "Switch to vegetarian meals 5 days a week",
            "Cutting out most meat cuts food emissions while lowering your weekly grocery bill.",
            "Diet",
            (f["diet_kg_per_year"]["mixed"] - f["diet_kg_per_year"]["vegetarian"]) * (5 / 7),
            diet_costs["mixed_to_vegetarian"] * (5 / 7),
            "Medium",
        )
    elif diet == "vegetarian":
        add_action(
            "Swap dairy for plant-based options 4 days a week",
            "Moving partway from vegetarian to vegan trims emissions from cheese and milk.",
            "Diet",
            (f["diet_kg_per_year"]["vegetarian"] - f["diet_kg_per_year"]["vegan"]) * (4 / 7),
            diet_costs["vegetarian_to_vegan"] * (4 / 7),
            "Easy",
        )

    # --- FLIGHTS & LONG TRIPS ACTIONS ---
    if yearly_flights >= 1:
        # Replace ~25% of annual flights (at least 1 trip) with rail or video calls
        trips_to_replace = max(1, round(yearly_flights * 0.25))
        if trips_to_replace > yearly_flights:
            trips_to_replace = yearly_flights
        label_trip = "trip" if trips_to_replace == 1 else "trips"
        add_action(
            f"Replace {trips_to_replace} flight/long {label_trip} per year with train or video calls",
            "Short flights carry a high CO2 spike per hour. Rail and virtual meetings save big.",
            "Flights & Trips",
            trips_to_replace * f["flight_kg_per_trip"],
            trips_to_replace * costs["avg_flight_trip"] * 0.60,
            "Medium",
        )
    if yearly_flights >= 8:
        extra_trips = max(2, round(yearly_flights * 0.20))
        add_action(
            f"Combine {extra_trips} extra business/leisure trips a year",
            "Bundling nearby visits into fewer round trips slashes both emissions and ticket costs.",
            "Flights & Trips",
            extra_trips * f["flight_kg_per_trip"],
            extra_trips * costs["avg_flight_trip"],
            "Medium",
        )

    # --- COOKING FUEL ACTIONS ---
    if fuel == "firewood":
        add_action(
            "Upgrade from firewood to clean LPG or electric cooking",
            "Clean stoves cut indoor smoke pollution dramatically and reduce deforestation.",
            "Cooking Fuel",
            f["cooking_fuel_kg_per_year"]["firewood"] - f["cooking_fuel_kg_per_year"]["electric"],
            40,
            "High",
        )
        add_action(
            "Adopt a household biogas digester",
            "Turning organic kitchen waste into cooking gas cuts firewood CO2 by over 85%.",
            "Cooking Fuel",
            f["cooking_fuel_kg_per_year"]["firewood"] - f["cooking_fuel_kg_per_year"]["biogas"],
            fuel_costs["firewood"] - fuel_costs["biogas"],
            "High",
        )
    elif fuel == "lpg":
        add_action(
            "Switch from LPG stove to electric induction",
            "Induction heats food faster with less wasted heat and lower indoor air pollution.",
            "Cooking Fuel",
            f["cooking_fuel_kg_per_year"]["lpg"] - f["cooking_fuel_kg_per_year"]["electric"],
            fuel_costs["lpg"] - fuel_costs["electric"],
            "Medium",
        )
    elif fuel == "electric":
        add_action(
            "Use lids, pressure cookers, and batch cooking",
            "Simple kitchen habits trim stove energy use by about 20% every month.",
            "Cooking Fuel",
            breakdown["Cooking Fuel"] * 0.20,
            fuel_costs["electric"] * 0.20,
            "Easy",
        )

    # --- UNIVERSAL HIGH-IMPACT HABITS (ensures 5 tips for every user) ---
    add_action(
        "Air-dry laundry & wash on cold",
        "Line-drying clothes and skipping hot wash cycles lowers energy bills year-round.",
        "Electricity",
        180,
        70,
        "Easy",
    )
    add_action(
        "Reduce household food waste with meal planning",
        "Planning meals and composting scraps keeps methane-producing waste out of landfills.",
        "Diet",
        160,
        280,
        "Easy",
    )
    add_action(
        "Repair & buy secondhand electronics or clothing",
        "Extending product lifespans avoids heavy manufacturing emissions and saves cash.",
        "Lifestyle",
        140,
        200,
        "Easy",
    )
    add_action(
        "Buy seasonal, locally grown produce",
        "Choosing local seasonal food cuts cold-storage and long-haul transport emissions.",
        "Diet",
        115,
        120,
        "Easy",
    )
    add_action(
        "Shorten hot showers & install a low-flow head",
        "Heating less water daily lowers utility bills and household energy demand.",
        "Electricity",
        95,
        85,
        "Easy",
    )

    # Sort descending by CO2 saved and keep the top 5
    candidates.sort(key=lambda item: item["co2_saved_kg"], reverse=True)
    top_five = candidates[:5]

    # Add 1-based rank number for easy UI display
    for index, action in enumerate(top_five, start=1):
        action["rank"] = index

    return top_five
