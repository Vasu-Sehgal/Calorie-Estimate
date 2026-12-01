import datetime as dt
import json
import os
import uuid
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import estimator
from .db import NUTRIENTS, PHOTO_DIR, db, get_setting, init_db, set_setting

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")

@asynccontextmanager
async def lifespan(_app):
    init_db()
    yield


app = FastAPI(title="Calorie Estimate", lifespan=lifespan)


def rows(cur):
    return [dict(r) for r in cur.fetchall()]


def load_presets(conn):
    return rows(conn.execute("SELECT * FROM presets ORDER BY sort, key"))


def presets_text(conn):
    return estimator.presets_context(load_presets(conn), get_setting(conn, "house_notes"))


# ---------------------------------------------------------------- people ----
class PersonIn(BaseModel):
    name: str
    kcal_goal: float = 2000
    protein_goal: float = 60


@app.get("/api/people")
def list_people():
    with db() as conn:
        return rows(conn.execute("SELECT * FROM people ORDER BY id"))


@app.put("/api/people/{pid}")
def update_person(pid: int, p: PersonIn):
    with db() as conn:
        conn.execute(
            "UPDATE people SET name=?, kcal_goal=?, protein_goal=? WHERE id=?",
            (p.name.strip() or "Person", p.kcal_goal, p.protein_goal, pid),
        )
        return dict(conn.execute("SELECT * FROM people WHERE id=?", (pid,)).fetchone())


# --------------------------------------------------------------- presets ----
class PresetIn(BaseModel):
    key: str
    category: str
    label: str
    amount: float = 0
    unit: str = ""
    note: str = ""


class PresetsIn(BaseModel):
    presets: list[PresetIn]
    house_notes: str = ""
    plate_tare_g: float = 0


@app.get("/api/presets")
def get_presets():
    with db() as conn:
        return {
            "presets": load_presets(conn),
            "house_notes": get_setting(conn, "house_notes"),
            "plate_tare_g": float(get_setting(conn, "plate_tare_g", "0") or 0),
        }


@app.put("/api/presets")
def save_presets(body: PresetsIn):
    with db() as conn:
        keys = []
        for i, p in enumerate(body.presets):
            key = p.key.strip() or f"custom_{uuid.uuid4().hex[:8]}"
            keys.append(key)
            conn.execute(
                "INSERT INTO presets(key, category, label, amount, unit, note, sort) VALUES (?,?,?,?,?,?,?) "
                "ON CONFLICT(key) DO UPDATE SET category=excluded.category, label=excluded.label, "
                "amount=excluded.amount, unit=excluded.unit, note=excluded.note, sort=excluded.sort",
                (key, p.category.strip() or "custom", p.label.strip(), p.amount, p.unit.strip(), p.note.strip(), i),
            )
        if keys:
            conn.execute(
                f"DELETE FROM presets WHERE key NOT IN ({','.join('?' * len(keys))})", keys
            )
        set_setting(conn, "house_notes", body.house_notes)
        set_setting(conn, "plate_tare_g", body.plate_tare_g)
    return get_presets()


@app.get("/api/presets/context")
def preview_context():
    """Exactly what is sent to the model alongside each estimate."""
    with db() as conn:
        return {"text": presets_text(conn)}


# -------------------------------------------------------------- estimate ----
@app.post("/api/estimate")
def estimate(
    weight_g: float = Form(...),
    description: str = Form(""),
    slot: str = Form("meal"),
    includes_plate: bool = Form(False),
    photo: Optional[UploadFile] = File(None),
):
    with db() as conn:
        tare = float(get_setting(conn, "plate_tare_g", "0") or 0)
        ctx = presets_text(conn)
    net = weight_g - tare if includes_plate else weight_g
    if net <= 0:
        raise HTTPException(400, "Weight must be more than the plate weight.")

    photo_name, api_img = None, None
    if photo is not None and photo.filename:
        raw = photo.file.read()
        if raw:
            try:
                stored, api_img = estimator.prepare_image(raw)
            except estimator.EstimateError as e:
                raise HTTPException(400, str(e))
            photo_name = f"{uuid.uuid4().hex}.jpg"
            with open(os.path.join(PHOTO_DIR, photo_name), "wb") as f:
                f.write(stored)
    if api_img is None and not description.strip():
        raise HTTPException(400, "Add a photo or a description.")
    try:
        result = estimator.estimate_plate(api_img, net, description, slot, ctx)
    except estimator.EstimateError as e:
        raise HTTPException(502, str(e))
    return {"photo": photo_name, "net_weight_g": net, "estimate": result}


# ----------------------------------------------------------------- meals ----
class MealIn(BaseModel):
    person_id: int
    eaten_on: str
    slot: str = "meal"
    description: str = ""
    weight_g: Optional[float] = None
    photo: Optional[str] = None
    kcal: float = 0
    protein_g: float = 0
    carbs_g: float = 0
    fat_g: float = 0
    fibre_g: float = 0
    sugar_g: float = 0
    sodium_mg: float = 0
    source: str = "manual"
    details: dict | list | str = ""


def _meal_values(m: MealIn):
    details = m.details if isinstance(m.details, str) else json.dumps(m.details)
    photo = os.path.basename(m.photo) if m.photo else None
    return (m.person_id, m.eaten_on, m.slot, m.description, m.weight_g, photo,
            *[getattr(m, n) for n in NUTRIENTS], m.source, details)


MEAL_COLS = ["person_id", "eaten_on", "slot", "description", "weight_g", "photo", *NUTRIENTS, "source", "details"]


@app.post("/api/meals")
def add_meal(m: MealIn):
    with db() as conn:
        cur = conn.execute(
            f"INSERT INTO meals({','.join(MEAL_COLS)}) VALUES ({','.join('?' * len(MEAL_COLS))})",
            _meal_values(m),
        )
        return dict(conn.execute("SELECT * FROM meals WHERE id=?", (cur.lastrowid,)).fetchone())


@app.put("/api/meals/{mid}")
def update_meal(mid: int, m: MealIn):
    with db() as conn:
        conn.execute(
            f"UPDATE meals SET {','.join(c + '=?' for c in MEAL_COLS)} WHERE id=?",
            (*_meal_values(m), mid),
        )
        row = conn.execute("SELECT * FROM meals WHERE id=?", (mid,)).fetchone()
        if not row:
            raise HTTPException(404)
        return dict(row)


@app.delete("/api/meals/{mid}")
def delete_meal(mid: int):
    with db() as conn:
        row = conn.execute("SELECT photo FROM meals WHERE id=?", (mid,)).fetchone()
        conn.execute("DELETE FROM meals WHERE id=?", (mid,))
    if row and row["photo"]:
        try:
            os.remove(os.path.join(PHOTO_DIR, row["photo"]))
        except OSError:
            pass
    return {"ok": True}


@app.get("/api/day")
def day(person_id: int, date: Optional[str] = None):
    date = date or dt.date.today().isoformat()
    with db() as conn:
        person = conn.execute("SELECT * FROM people WHERE id=?", (person_id,)).fetchone()
        if not person:
            raise HTTPException(404, "No such person")
        meals = rows(conn.execute(
            "SELECT * FROM meals WHERE person_id=? AND eaten_on=? ORDER BY created_at", (person_id, date)
        ))
    totals = {n: round(sum((m[n] or 0) for m in meals), 1) for n in NUTRIENTS}
    return {"date": date, "person": dict(person), "meals": meals, "totals": totals}


@app.get("/api/history")
def history(person_id: int, days: int = 14):
    start = (dt.date.today() - dt.timedelta(days=days - 1)).isoformat()
    sums = ", ".join(f"ROUND(SUM({n}),1) AS {n}" for n in NUTRIENTS)
    with db() as conn:
        return rows(conn.execute(
            f"SELECT eaten_on, COUNT(*) AS meals, {sums} FROM meals "
            "WHERE person_id=? AND eaten_on>=? GROUP BY eaten_on ORDER BY eaten_on DESC",
            (person_id, start),
        ))


# ------------------------------------------------------------------ pots ----
class PotIn(BaseModel):
    name: str
    ingredients: str
    cooked_weight_g: float
    cooked_on: Optional[str] = None


class PotUpdate(BaseModel):
    name: str
    cooked_weight_g: float
    kcal: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fibre_g: float
    sugar_g: float
    sodium_mg: float
    archived: bool = False


@app.get("/api/pots")
def list_pots(include_archived: bool = False):
    q = "SELECT * FROM pots" + ("" if include_archived else " WHERE archived=0") + " ORDER BY id DESC LIMIT 50"
    with db() as conn:
        return rows(conn.execute(q))


@app.post("/api/pots")
def add_pot(p: PotIn):
    if p.cooked_weight_g <= 0 or not p.ingredients.strip():
        raise HTTPException(400, "Add the ingredients and the cooked weight of the pot.")
    with db() as conn:
        ctx = presets_text(conn)
    try:
        result = estimator.estimate_pot(p.name, p.ingredients, p.cooked_weight_g, ctx)
    except estimator.EstimateError as e:
        raise HTTPException(502, str(e))
    t = result["totals"]
    with db() as conn:
        cur = conn.execute(
            f"INSERT INTO pots(name, cooked_on, ingredients, cooked_weight_g, {','.join(NUTRIENTS)}, notes) "
            f"VALUES (?,?,?,?,{','.join('?' * len(NUTRIENTS))},?)",
            (p.name.strip() or "Pot", p.cooked_on or dt.date.today().isoformat(), p.ingredients,
             p.cooked_weight_g, *[t[n] for n in NUTRIENTS], json.dumps(result)),
        )
        return dict(conn.execute("SELECT * FROM pots WHERE id=?", (cur.lastrowid,)).fetchone())


@app.put("/api/pots/{pid}")
def update_pot(pid: int, p: PotUpdate):
    with db() as conn:
        conn.execute(
            f"UPDATE pots SET name=?, cooked_weight_g=?, {','.join(n + '=?' for n in NUTRIENTS)}, archived=? WHERE id=?",
            (p.name, p.cooked_weight_g, *[getattr(p, n) for n in NUTRIENTS], int(p.archived), pid),
        )
        return dict(conn.execute("SELECT * FROM pots WHERE id=?", (pid,)).fetchone())


@app.delete("/api/pots/{pid}")
def delete_pot(pid: int):
    with db() as conn:
        conn.execute("DELETE FROM pots WHERE id=?", (pid,))
    return {"ok": True}


# ---------------------------------------------------------------- static ----
@app.get("/api/health")
def health():
    return {"ok": True, "model": estimator.MODEL, "mock": estimator.MOCK}


@app.get("/photos/{name}")
def photo(name: str):
    path = os.path.join(PHOTO_DIR, os.path.basename(name))
    if not os.path.isfile(path):
        raise HTTPException(404)
    return FileResponse(path, media_type="image/jpeg")


app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
