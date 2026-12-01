import io
import json
import os
import sys
import types

import pytest
from PIL import Image


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ESTIMATOR_MOCK", "1")
    monkeypatch.setenv("PEOPLE", "Alice,Bob")
    for m in [m for m in sys.modules if m.startswith("app")]:
        del sys.modules[m]
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as c:
        yield c


def jpeg_with_gps():
    img = Image.new("RGB", (2000, 1500), (200, 120, 40))
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"  # Make
    buf = io.BytesIO()
    img.save(buf, "JPEG", exif=exif)
    return buf.getvalue()


def test_people_seeded(client):
    people = client.get("/api/people").json()
    assert [p["name"] for p in people] == ["Alice", "Bob"]


def test_estimate_save_and_day_totals(client, tmp_path):
    client.put("/api/presets", json={**client.get("/api/presets").json(), "plate_tare_g": 100})
    r = client.post(
        "/api/estimate",
        data={"weight_g": "500", "description": "dal rice", "slot": "lunch", "includes_plate": "true"},
        files={"photo": ("p.jpg", jpeg_with_gps(), "image/jpeg")},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["net_weight_g"] == 400
    photo = body["photo"]
    stored = Image.open(tmp_path / "photos" / photo)
    assert max(stored.size) <= 1600
    assert not stored.getexif()  # metadata stripped

    t = body["estimate"]["totals"]
    meal = {"person_id": 1, "eaten_on": "2026-12-01", "slot": "lunch", "description": "dal rice",
            "weight_g": 400, "photo": photo, "source": "photo", "details": body["estimate"], **t}
    assert client.post("/api/meals", json=meal).status_code == 200
    client.post("/api/meals", json={**meal, "photo": None, "kcal": 100})
    day = client.get("/api/day", params={"person_id": 1, "date": "2026-12-01"}).json()
    assert len(day["meals"]) == 2
    assert day["totals"]["kcal"] == t["kcal"] + 100
    other = client.get("/api/day", params={"person_id": 2, "date": "2026-12-01"}).json()
    assert other["meals"] == []

    mid = day["meals"][1]["id"]
    assert client.delete(f"/api/meals/{mid}").json() == {"ok": True}
    assert client.get("/photos/" + photo).status_code == 200


def test_estimate_needs_photo_or_description(client):
    r = client.post("/api/estimate", data={"weight_g": "300"})
    assert r.status_code == 400


def test_presets_roundtrip_and_context(client):
    data = client.get("/api/presets").json()
    assert len(data["presets"]) > 40
    presets = [p for p in data["presets"] if p["key"] != "beer"]
    presets.append({"key": "", "category": "fats", "label": "Mustard oil for fish", "amount": 2, "unit": "tbsp", "note": ""})
    out = client.put("/api/presets", json={"presets": presets, "house_notes": "No sugar in tea.", "plate_tare_g": 350}).json()
    keys = {p["key"] for p in out["presets"]}
    assert "beer" not in keys
    assert out["plate_tare_g"] == 350
    ctx = client.get("/api/presets/context").json()["text"]
    assert "Mustard oil for fish: 2 tbsp" in ctx
    assert "No sugar in tea." in ctx


def test_pots(client):
    r = client.post("/api/pots", json={"name": "Rajma", "ingredients": "250 g rajma\n3 tbsp oil", "cooked_weight_g": 1200})
    assert r.status_code == 200, r.text
    pot = r.json()
    assert pot["kcal"] > 0
    pots = client.get("/api/pots").json()
    assert pots[0]["name"] == "Rajma"
    upd = {k: pot[k] for k in ["name", "cooked_weight_g", "kcal", "protein_g", "carbs_g", "fat_g", "fibre_g", "sugar_g", "sodium_mg"]}
    client.put(f"/api/pots/{pot['id']}", json={**upd, "archived": True})
    assert client.get("/api/pots").json() == []


def test_request_sent_to_claude_has_no_personal_data(client, monkeypatch):
    """The real API path: check exactly what would be sent."""
    from app import estimator

    sent = {}

    class FakeMessages:
        def create(self, **kw):
            sent.update(kw)
            result = {"items": [], "totals": {k: 1 for k in ["kcal", "protein_g", "carbs_g", "fat_g", "fibre_g", "sugar_g", "sodium_mg"]},
                      "confidence": "low", "assumptions": []}
            return types.SimpleNamespace(stop_reason="end_turn", model="m",
                                         content=[types.SimpleNamespace(type="text", text=json.dumps(result))])

    fake = types.SimpleNamespace(beta=types.SimpleNamespace(messages=FakeMessages()))
    monkeypatch.setattr(estimator, "MOCK", False)
    monkeypatch.setattr(estimator, "client", lambda: fake)
    r = client.post("/api/estimate", data={"weight_g": "250", "description": "poha"},
                    files={"photo": ("p.jpg", jpeg_with_gps(), "image/jpeg")})
    assert r.status_code == 200, r.text
    blob = json.dumps(sent)
    assert "Alice" not in blob and "Bob" not in blob
    assert sent["model"] == estimator.MODEL
    assert sent["output_config"]["format"]["type"] == "json_schema"
    assert "Household presets" in sent["system"]
    content = sent["messages"][0]["content"]
    assert content[0]["type"] == "image"
    assert "250 g" in content[1]["text"]


def test_refusal_is_reported(client, monkeypatch):
    from app import estimator

    class FakeMessages:
        def create(self, **kw):
            return types.SimpleNamespace(stop_reason="refusal", model="m", content=[])

    monkeypatch.setattr(estimator, "MOCK", False)
    monkeypatch.setattr(estimator, "client", lambda: types.SimpleNamespace(beta=types.SimpleNamespace(messages=FakeMessages())))
    r = client.post("/api/estimate", data={"weight_g": "250", "description": "poha"})
    assert r.status_code == 502
    assert "declined" in r.json()["detail"]
