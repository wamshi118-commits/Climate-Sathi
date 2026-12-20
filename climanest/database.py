"""
database.py
-----------
Handles SQLite database setup and queries for ClimaNest.
Uses Python's built-in sqlite3 module, so no external database server is needed.
"""

import os
import sqlite3
from datetime import datetime, timedelta

# Save the SQLite file inside the project folder
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "climanest.db")


def get_connection():
    """Open a connection to the SQLite database with dict-like row access."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """
    Create the calculations table if it does not exist yet.
    If the table is empty, insert a few realistic starter entries so the
    Community Leaderboard looks lively during a first-time hackathon demo.
    """
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS calculations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nickname TEXT NOT NULL,
            city TEXT NOT NULL,
            total_co2_kg REAL NOT NULL,
            potential_savings_kg REAL NOT NULL DEFAULT 0,
            trees_saved REAL NOT NULL DEFAULT 0,
            commute_mode TEXT,
            diet_type TEXT,
            created_at TEXT NOT NULL
        )
        """
    )

    # Check if there are already rows in the table
    cursor.execute("SELECT COUNT(*) FROM calculations")
    count = cursor.fetchone()[0]

    if count == 0:
        today = datetime.now()
        starter_rows = [
            ("Maya S.", "Kathmandu", 2140.0, 520.0, 24.8, "Walk / Cycle", "Vegetarian", (today - timedelta(days=5)).strftime("%Y-%m-%d")),
            ("Liam K.", "Portland", 2680.5, 690.0, 32.9, "Bus / Public Transit", "Vegetarian", (today - timedelta(days=4)).strftime("%Y-%m-%d")),
            ("Aarav P.", "Pune", 3120.0, 810.0, 38.6, "Electric Vehicle", "Mixed", (today - timedelta(days=3)).strftime("%Y-%m-%d")),
            ("Sofia R.", "Madrid", 3580.4, 980.0, 46.7, "Bus / Public Transit", "Mixed", (today - timedelta(days=2)).strftime("%Y-%m-%d")),
            ("Noah T.", "Toronto", 4290.2, 1340.0, 63.8, "Car (Petrol/Diesel)", "Meat-Heavy", (today - timedelta(days=1)).strftime("%Y-%m-%d")),
        ]
        cursor.executemany(
            """
            INSERT INTO calculations (
                nickname, city, total_co2_kg, potential_savings_kg,
                trees_saved, commute_mode, diet_type, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            starter_rows,
        )

    conn.commit()
    conn.close()


def save_calculation(result):
    """Save a completed carbon footprint calculation to SQLite."""
    conn = get_connection()
    cursor = conn.cursor()

    date_str = datetime.now().strftime("%Y-%m-%d")
    cursor.execute(
        """
        INSERT INTO calculations (
            nickname, city, total_co2_kg, potential_savings_kg,
            trees_saved, commute_mode, diet_type, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            result["nickname"],
            result["city"],
            result["total_co2_kg"],
            result["total_potential_savings_kg"],
            result["trees_equivalent"]["saved_by_action_plan"],
            result["inputs_summary"]["commute_mode_label"],
            result["inputs_summary"]["diet_label"],
            date_str,
        ),
    )

    new_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return new_id


def get_community_summary(limit=20):
    """
    Fetch the community leaderboard (lowest footprints first)
    plus aggregate stats for the Community / Progress page.
    """
    conn = get_connection()
    cursor = conn.cursor()

    # Lowest footprints first (top eco-performers at the top)
    cursor.execute(
        """
        SELECT id, nickname, city, total_co2_kg, potential_savings_kg,
               trees_saved, commute_mode, diet_type, created_at
        FROM calculations
        ORDER BY total_co2_kg ASC, created_at DESC
        LIMIT ?
        """,
        (limit,),
    )
    leaderboard = [dict(row) for row in cursor.fetchall()]

    # Overall community totals
    cursor.execute(
        """
        SELECT
            COUNT(*) AS total_participants,
            COALESCE(SUM(potential_savings_kg), 0) AS total_co2_saved_kg,
            COALESCE(SUM(trees_saved), 0) AS total_trees_equiv,
            COALESCE(AVG(total_co2_kg), 0) AS average_footprint_kg,
            COALESCE(MIN(total_co2_kg), 0) AS lowest_footprint_kg
        FROM calculations
        """
    )
    stats_row = dict(cursor.fetchone())
    conn.close()

    return {
        "stats": {
            "total_participants": stats_row["total_participants"],
            "total_co2_saved_kg": round(stats_row["total_co2_saved_kg"], 1),
            "total_trees_equiv": round(stats_row["total_trees_equiv"], 1),
            "average_footprint_kg": round(stats_row["average_footprint_kg"], 1),
            "lowest_footprint_kg": round(stats_row["lowest_footprint_kg"], 1),
        },
        "leaderboard": leaderboard,
    }
