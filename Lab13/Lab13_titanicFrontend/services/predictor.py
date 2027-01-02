"""Model loading, preprocessing, validation, and prediction service.

Preserves the exact preprocessing and model logic from Untitled5.ipynb and
loads modelRandomForest.pkl without modifying any existing project files.
"""

from __future__ import annotations

from bisect import bisect_left
import math
from pathlib import Path
from typing import Any

import joblib
from joblib.numpy_pickle import NumpyUnpickler
import numpy as np
import pandas as pd
from sklearn.preprocessing import LabelEncoder
import sklearn.tree._tree as _tree

BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_PATH = BASE_DIR / "modelRandomForest.pkl"
TRAIN_CSV_PATH = BASE_DIR / "train.csv"

FEATURE_ORDER = [
    "PassengerId",
    "Pclass",
    "Sex",
    "Age",
    "SibSp",
    "Parch",
    "Ticket",
    "Fare",
    "Cabin",
    "Embarked",
]

DEMO_PRESETS = {
    "valid_survived": {
        "PassengerId": "2",
        "Pclass": "1",
        "Sex": "female",
        "Age": "38",
        "SibSp": "1",
        "Parch": "0",
        "Ticket": "PC 17599",
        "Fare": "71.2833",
        "Cabin": "C85",
        "Embarked": "C",
    },
    "valid_not_survived": {
        "PassengerId": "1",
        "Pclass": "3",
        "Sex": "male",
        "Age": "22",
        "SibSp": "1",
        "Parch": "0",
        "Ticket": "A/5 21171",
        "Fare": "7.25",
        "Cabin": "B96 B98",
        "Embarked": "S",
    },
    "invalid_missing": {
        "PassengerId": "999",
        "Pclass": "5",
        "Sex": "female",
        "Age": "",
        "SibSp": "-1",
        "Parch": "0",
        "Ticket": "",
        "Fare": "-10",
        "Cabin": "C85",
        "Embarked": "X",
    },
}


class _CompatTree(_tree.Tree):
    """Compatibility subclass to load scikit-learn 1.6.x Trees in newer versions."""

    def __new__(cls, n_features: int, n_classes: Any, n_outputs: int, *rest: Any):
        if not rest:
            rest = (np.full(n_features, -1, dtype=np.intp),)
        return super().__new__(cls, n_features, n_classes, n_outputs, *rest)

    def __setstate__(self, state: dict[str, Any]) -> None:
        nodes = state["nodes"]
        if nodes.dtype != _tree.NODE_DTYPE:
            upgraded = np.zeros(len(nodes), dtype=_tree.NODE_DTYPE)
            for name in nodes.dtype.names:
                upgraded[name] = nodes[name]
            if "split_kind" not in nodes.dtype.names and "split_kind" in _tree.NODE_DTYPE.names:
                upgraded["split_kind"] = np.where(nodes["feature"] >= 0, 0, -1)
            state = dict(state)
            state["nodes"] = upgraded
        super().__setstate__(state)


class _CompatNumpyUnpickler(NumpyUnpickler):
    """Joblib unpickler that maps pickled sklearn Tree objects to _CompatTree."""

    def find_class(self, module: str, name: str) -> Any:
        if module == "sklearn.tree._tree" and name == "Tree":
            return _CompatTree
        return super().find_class(module, name)


def load_model(model_path: Path = MODEL_PATH):
    """Load the saved RandomForestClassifier without altering the pickle file."""
    try:
        model = joblib.load(model_path)
    except TypeError:
        with model_path.open("rb") as fh:
            model = _CompatNumpyUnpickler(
                str(model_path), fh, ensure_native_byte_order="auto"
            ).load()

    for est in getattr(model, "estimators_", []):
        if not hasattr(est, "is_categorical_"):
            est.is_categorical_ = None
    return model


def build_preprocessors(train_csv_path: Path = TRAIN_CSV_PATH) -> dict[str, Any]:
    """Reconstruct exact LabelEncoders and imputation defaults from train.csv."""
    df = pd.read_csv(train_csv_path)

    modes = {}
    for col in ("Cabin", "Embarked"):
        mode_val = df[col].mode()[0]
        modes[col] = mode_val
        df[col] = df[col].fillna(mode_val)

    df = df.drop(columns=["Name"])
    age_median = df["Age"].median()
    df["Age"] = df["Age"].fillna(age_median)

    for col in ("Age", "Fare"):
        df[col] = df[col].astype("int64")

    encoders: dict[str, LabelEncoder] = {}
    for col in ("Sex", "Ticket", "Cabin", "Embarked"):
        le = LabelEncoder()
        le.fit(df[col].unique())
        encoders[col] = le

    return {
        "encoders": encoders,
        "modes": modes,
        "age_median": age_median,
        "ticket_samples": list(encoders["Ticket"].classes_),
        "cabin_samples": list(encoders["Cabin"].classes_),
    }


MODEL = load_model()
PREPROC = build_preprocessors()


def _parse_strict_int(raw: Any, field: str, min_val: int, max_val: int | None = None) -> int:
    text = "" if raw is None else str(raw).strip()
    if not text:
        raise ValueError(f"{field} is required.")
    try:
        val = float(text)
    except ValueError as exc:
        raise ValueError(f"{field} must be a valid integer.") from exc
    if not math.isfinite(val) or not val.is_integer():
        raise ValueError(f"{field} must be a whole number (integer).")
    int_val = int(val)
    if int_val < min_val:
        raise ValueError(f"{field} must be at least {min_val}.")
    if max_val is not None and int_val > max_val:
        raise ValueError(f"{field} must be at most {max_val}.")
    return int_val


def _parse_float_to_int64(raw: Any, field: str, min_val: float, max_val: float) -> int:
    text = "" if raw is None else str(raw).strip()
    if not text:
        raise ValueError(f"{field} is required.")
    try:
        val = float(text)
    except ValueError as exc:
        raise ValueError(f"{field} must be a valid number.") from exc
    if not math.isfinite(val):
        raise ValueError(f"{field} must be a finite number.")
    if val < min_val or val > max_val:
        raise ValueError(f"{field} must be between {min_val} and {max_val}.")
    return int(val)


def _encode_sex(raw: Any) -> tuple[int, str | None]:
    text = "" if raw is None else str(raw).strip().lower()
    if not text:
        raise ValueError("Sex is required ('female' or 'male').")
    le: LabelEncoder = PREPROC["encoders"]["Sex"]
    if text in set(le.classes_):
        return int(le.transform([text])[0]), None
    if text in {"0", "1"}:
        return int(text), None
    raise ValueError("Sex must be 'female' or 'male'.")


def _encode_embarked(raw: Any) -> tuple[int, str | None]:
    text = "" if raw is None else str(raw).strip().upper()
    if not text:
        raise ValueError("Embarked is required ('C', 'Q', or 'S').")
    le: LabelEncoder = PREPROC["encoders"]["Embarked"]
    if text in set(le.classes_):
        return int(le.transform([text])[0]), None
    if text in {"0", "1", "2"}:
        return int(text), None
    raise ValueError("Embarked must be 'C', 'Q', or 'S'.")


def _encode_high_cardinality(raw: Any, field: str) -> tuple[int, str | None]:
    text = "" if raw is None else str(raw).strip()
    if not text:
        raise ValueError(f"{field} is required.")
    le: LabelEncoder = PREPROC["encoders"][field]
    classes = list(le.classes_)
    if text in set(classes):
        return int(le.transform([text])[0]), None

    if text.isdigit():
        idx = int(text)
        if 0 <= idx < len(classes):
            return idx, f"{field} interpreted as encoded index {idx}."

    pos = min(bisect_left(classes, text), len(classes) - 1)
    return pos, (
        f"{field} '{text}' was not seen during training; "
        f"mapped to nearest training code {pos}."
    )


def validate_and_encode(
    payload: dict[str, Any],
) -> tuple[dict[str, int] | None, dict[str, str], list[str]]:
    """Validate all 10 required passenger features and encode them identically to Untitled5.ipynb."""
    errors: dict[str, str] = {}
    notes: list[str] = []
    encoded: dict[str, int] = {}

    parsers = {
        "PassengerId": lambda v: _parse_strict_int(v, "PassengerId", 1),
        "Pclass": lambda v: _parse_strict_int(v, "Pclass", 1, 3),
        "Age": lambda v: _parse_float_to_int64(v, "Age", 0.0, 120.0),
        "SibSp": lambda v: _parse_strict_int(v, "SibSp", 0, 20),
        "Parch": lambda v: _parse_strict_int(v, "Parch", 0, 20),
        "Fare": lambda v: _parse_float_to_int64(v, "Fare", 0.0, 10000.0),
    }

    for field, fn in parsers.items():
        try:
            encoded[field] = fn(payload.get(field))
        except ValueError as exc:
            errors[field] = str(exc)

    for field, fn in (
        ("Sex", _encode_sex),
        ("Ticket", lambda v: _encode_high_cardinality(v, "Ticket")),
        ("Cabin", lambda v: _encode_high_cardinality(v, "Cabin")),
        ("Embarked", _encode_embarked),
    ):
        try:
            val, note = fn(payload.get(field))
            encoded[field] = val
            if note:
                notes.append(note)
        except ValueError as exc:
            errors[field] = str(exc)

    if errors:
        return None, errors, notes

    ordered = {name: encoded[name] for name in FEATURE_ORDER}
    return ordered, {}, notes


def predict_passenger(encoded: dict[str, int]) -> dict[str, Any]:
    """Run RandomForest prediction using the exact feature order expected by the model."""
    frame = pd.DataFrame([encoded], columns=FEATURE_ORDER)
    pred = int(MODEL.predict(frame)[0])
    proba = MODEL.predict_proba(frame)[0]
    return {
        "survived": pred,
        "label": "Survived" if pred == 1 else "Did Not Survive",
        "probability_not_survived": round(float(proba[0]) * 100, 2),
        "probability_survived": round(float(proba[1]) * 100, 2),
        "encoded_features": encoded,
    }
