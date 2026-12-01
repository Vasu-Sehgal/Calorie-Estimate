import os
import sqlite3
from contextlib import contextmanager

from .presets_seed import DEFAULT_HOUSE_NOTES, DEFAULT_PRESETS

DATA_DIR = os.environ.get("DATA_DIR", "/data")
DB_PATH = os.path.join(DATA_DIR, "tracker.db")
PHOTO_DIR = os.path.join(DATA_DIR, "photos")

NUTRIENTS = ["kcal", "protein_g", "carbs_g", "fat_g", "fibre_g", "sugar_g", "sodium_mg"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS people (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    kcal_goal REAL NOT NULL DEFAULT 2000,
    protein_goal REAL NOT NULL DEFAULT 60
);
CREATE TABLE IF NOT EXISTS presets (
    key TEXT PRIMARY KEY,
    category TEXT NOT NULL,
    label TEXT NOT NULL,
    amount REAL NOT NULL DEFAULT 0,
    unit TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    sort INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS pots (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    cooked_on TEXT NOT NULL,
    ingredients TEXT NOT NULL,
    cooked_weight_g REAL NOT NULL,
    kcal REAL, protein_g REAL, carbs_g REAL, fat_g REAL,
    fibre_g REAL, sugar_g REAL, sodium_mg REAL,
    notes TEXT NOT NULL DEFAULT '',
    archived INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS meals (
    id INTEGER PRIMARY KEY,
    person_id INTEGER NOT NULL REFERENCES people(id),
    eaten_on TEXT NOT NULL,
    slot TEXT NOT NULL DEFAULT 'meal',
    description TEXT NOT NULL DEFAULT '',
    weight_g REAL,
    photo TEXT,
    kcal REAL, protein_g REAL, carbs_g REAL, fat_g REAL,
    fibre_g REAL, sugar_g REAL, sodium_mg REAL,
    source TEXT NOT NULL DEFAULT 'manual',
    details TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE INDEX IF NOT EXISTS meals_person_day ON meals(person_id, eaten_on);
"""


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def db():
    conn = connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    os.makedirs(PHOTO_DIR, exist_ok=True)
    with db() as conn:
        conn.executescript(SCHEMA)
        if conn.execute("SELECT COUNT(*) FROM people").fetchone()[0] == 0:
            names = [n.strip() for n in os.environ.get("PEOPLE", "Me,Partner").split(",") if n.strip()]
            for name in names[:2] or ["Me", "Partner"]:
                conn.execute("INSERT INTO people(name) VALUES (?)", (name,))
        # Add any default presets that don't exist yet (keeps user edits).
        for i, (cat, key, label, amount, unit, note) in enumerate(DEFAULT_PRESETS):
            conn.execute(
                "INSERT OR IGNORE INTO presets(key, category, label, amount, unit, note, sort)"
                " VALUES (?,?,?,?,?,?,?)",
                (key, cat, label, amount, unit, note, i),
            )
        conn.execute(
            "INSERT OR IGNORE INTO settings(key, value) VALUES ('house_notes', ?)",
            (DEFAULT_HOUSE_NOTES,),
        )
        conn.execute("INSERT OR IGNORE INTO settings(key, value) VALUES ('plate_tare_g', '0')")


def get_setting(conn, key, default=""):
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(conn, key, value):
    conn.execute(
        "INSERT INTO settings(key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, str(value)),
    )
