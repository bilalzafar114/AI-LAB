from pathlib import Path
import math

import joblib
import pandas as pd
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

MODEL_PATH = Path(__file__).resolve().parent / "model.pkl"
model = joblib.load(MODEL_PATH)

FEATURE_COLUMNS = [
    "reading score",
    "writing score",
    "gender_male",
    "race/ethnicity_group B",
    "race/ethnicity_group C",
    "race/ethnicity_group D",
    "race/ethnicity_group E",
    "parental level of education_bachelor's degree",
    "parental level of education_high school",
    "parental level of education_master's degree",
    "parental level of education_some college",
    "parental level of education_some high school",
    "lunch_standard",
    "test preparation course_none",
]

GENDER_OPTIONS = ["female", "male"]
RACE_OPTIONS = ["group A", "group B", "group C", "group D", "group E"]
EDUCATION_OPTIONS = [
    "associate's degree",
    "bachelor's degree",
    "high school",
    "master's degree",
    "some college",
    "some high school",
]
LUNCH_OPTIONS = ["free/reduced", "standard"]
TEST_PREP_OPTIONS = ["completed", "none"]


def validate_and_encode(payload: dict) -> tuple[pd.DataFrame | None, list[str]]:
    """Validate raw form/JSON inputs and encode them into the 14 model features."""
    errors: list[str] = []

    def parse_score(field_key: str, label: str) -> float | None:
        raw = payload.get(field_key)
        if raw is None or str(raw).strip() == "":
            errors.append(f"{label} is required (must be a number between 0 and 100).")
            return None
        try:
            value = float(str(raw).strip())
        except ValueError:
            errors.append(f"{label} must be a valid number (got '{raw}').")
            return None
        if not math.isfinite(value):
            errors.append(f"{label} must be a finite number.")
            return None
        if value < 0 or value > 100:
            errors.append(f"{label} must be between 0 and 100 (got {value:g}).")
            return None
        return value

    reading_score = parse_score("reading_score", "Reading Score")
    writing_score = parse_score("writing_score", "Writing Score")

    gender = str(payload.get("gender", "")).strip()
    if gender not in GENDER_OPTIONS:
        errors.append(f"Gender must be one of: {', '.join(GENDER_OPTIONS)}.")

    race = str(payload.get("race_ethnicity", "")).strip()
    if race not in RACE_OPTIONS:
        errors.append(f"Race/Ethnicity must be one of: {', '.join(RACE_OPTIONS)}.")

    education = str(payload.get("parental_education", "")).strip()
    if education not in EDUCATION_OPTIONS:
        errors.append(
            f"Parental Level of Education must be one of: {', '.join(EDUCATION_OPTIONS)}."
        )

    lunch = str(payload.get("lunch", "")).strip()
    if lunch not in LUNCH_OPTIONS:
        errors.append(f"Lunch Type must be one of: {', '.join(LUNCH_OPTIONS)}.")

    test_prep = str(payload.get("test_prep", "")).strip()
    if test_prep not in TEST_PREP_OPTIONS:
        errors.append(
            f"Test Preparation Course must be one of: {', '.join(TEST_PREP_OPTIONS)}."
        )

    if errors:
        return None, errors

    row = {
        "reading score": reading_score,
        "writing score": writing_score,
        "gender_male": 1 if gender == "male" else 0,
        "race/ethnicity_group B": 1 if race == "group B" else 0,
        "race/ethnicity_group C": 1 if race == "group C" else 0,
        "race/ethnicity_group D": 1 if race == "group D" else 0,
        "race/ethnicity_group E": 1 if race == "group E" else 0,
        "parental level of education_bachelor's degree": (
            1 if education == "bachelor's degree" else 0
        ),
        "parental level of education_high school": 1 if education == "high school" else 0,
        "parental level of education_master's degree": (
            1 if education == "master's degree" else 0
        ),
        "parental level of education_some college": 1 if education == "some college" else 0,
        "parental level of education_some high school": (
            1 if education == "some high school" else 0
        ),
        "lunch_standard": 1 if lunch == "standard" else 0,
        "test preparation course_none": 1 if test_prep == "none" else 0,
    }
    return pd.DataFrame([row], columns=FEATURE_COLUMNS), []


def default_form_values() -> dict:
    return {
        "reading_score": "72",
        "writing_score": "74",
        "gender": "female",
        "race_ethnicity": "group B",
        "parental_education": "bachelor's degree",
        "lunch": "standard",
        "test_prep": "none",
    }


@app.route("/", methods=["GET", "POST"])
def index():
    form_data = default_form_values()
    prediction = None
    errors: list[str] = []
    status_code = 200

    if request.method == "POST":
        form_data = {
            "reading_score": request.form.get("reading_score", ""),
            "writing_score": request.form.get("writing_score", ""),
            "gender": request.form.get("gender", ""),
            "race_ethnicity": request.form.get("race_ethnicity", ""),
            "parental_education": request.form.get("parental_education", ""),
            "lunch": request.form.get("lunch", ""),
            "test_prep": request.form.get("test_prep", ""),
        }
        features_df, errors = validate_and_encode(form_data)
        if errors:
            status_code = 400
        else:
            raw_pred = float(model.predict(features_df)[0])
            prediction = round(max(0.0, min(100.0, raw_pred)), 2)

    return (
        render_template(
            "index.html",
            form_data=form_data,
            prediction=prediction,
            errors=errors,
            gender_options=GENDER_OPTIONS,
            race_options=RACE_OPTIONS,
            education_options=EDUCATION_OPTIONS,
            lunch_options=LUNCH_OPTIONS,
            test_prep_options=TEST_PREP_OPTIONS,
        ),
        status_code,
    )


@app.route("/predict", methods=["POST"])
def predict_api():
    payload = request.get_json(silent=True)
    if payload is None:
        payload = request.form.to_dict()

    features_df, errors = validate_and_encode(payload)
    if errors:
        return jsonify({"error": "Validation failed", "details": errors}), 400

    raw_pred = float(model.predict(features_df)[0])
    prediction = round(max(0.0, min(100.0, raw_pred)), 2)
    return jsonify({"predicted_math_score": prediction}), 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
