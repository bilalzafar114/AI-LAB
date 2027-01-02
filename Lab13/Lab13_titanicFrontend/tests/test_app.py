"""Tests for the single-page Titanic Flask application."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import app as flask_app
from services.predictor import DEMO_PRESETS


def test_home_page_and_static_assets():
    client = flask_app.app.test_client()
    resp = client.get("/")
    assert resp.status_code == 200
    assert b"Titanic Survival Predictor" in resp.data
    assert b"/static/css/style.css" in resp.data
    assert b"/static/js/main.js" in resp.data

    assert client.get("/static/css/style.css").status_code == 200
    assert client.get("/static/js/main.js").status_code == 200


def test_valid_passenger_survived():
    client = flask_app.app.test_client()
    payload = DEMO_PRESETS["valid_survived"]

    resp_html = client.post("/", data=payload)
    assert resp_html.status_code == 200
    assert b"Survived" in resp_html.data

    resp_json = client.post("/", json=payload)
    assert resp_json.status_code == 200
    body = resp_json.get_json()
    assert body["ok"] is True
    assert body["prediction"]["survived"] == 1
    assert body["prediction"]["encoded_features"] == {
        "PassengerId": 2,
        "Pclass": 1,
        "Sex": 0,
        "Age": 38,
        "SibSp": 1,
        "Parch": 0,
        "Ticket": 596,
        "Fare": 71,
        "Cabin": 81,
        "Embarked": 0,
    }


def test_valid_passenger_not_survived():
    client = flask_app.app.test_client()
    payload = DEMO_PRESETS["valid_not_survived"]

    resp_html = client.post("/", data=payload)
    assert resp_html.status_code == 200
    assert b"Did Not Survive" in resp_html.data

    resp_json = client.post("/", json=payload)
    assert resp_json.status_code == 200
    body = resp_json.get_json()
    assert body["ok"] is True
    assert body["prediction"]["survived"] == 0
    assert body["prediction"]["encoded_features"] == {
        "PassengerId": 1,
        "Pclass": 3,
        "Sex": 1,
        "Age": 22,
        "SibSp": 1,
        "Parch": 0,
        "Ticket": 523,
        "Fare": 7,
        "Cabin": 47,
        "Embarked": 2,
    }


def test_invalid_and_missing_passenger():
    client = flask_app.app.test_client()
    payload = DEMO_PRESETS["invalid_missing"]

    resp_html = client.post("/", data=payload)
    assert resp_html.status_code == 400
    assert b"Validation Failed" in resp_html.data

    resp_json = client.post("/", json=payload)
    assert resp_json.status_code == 400
    body = resp_json.get_json()
    assert body["ok"] is False
    assert set(body["errors"].keys()) == {
        "Age",
        "Embarked",
        "Fare",
        "Pclass",
        "SibSp",
        "Ticket",
    }
