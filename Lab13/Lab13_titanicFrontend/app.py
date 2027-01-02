"""Single-page Flask entry point for the Titanic Survival Predictor."""

from __future__ import annotations

from flask import Flask, jsonify, render_template, request

from services.predictor import (
    DEMO_PRESETS,
    PREPROC,
    predict_passenger,
    validate_and_encode,
)

app = Flask(__name__)


def _render_page(
    *,
    form_data: dict | None = None,
    errors: dict | None = None,
    result: dict | None = None,
    notes: list[str] | None = None,
    status_code: int = 200,
):
    return (
        render_template(
            "index.html",
            form_data=form_data or {},
            errors=errors or {},
            result=result,
            notes=notes or [],
            presets_json=DEMO_PRESETS,
            ticket_samples=PREPROC["ticket_samples"],
            cabin_samples=PREPROC["cabin_samples"],
        ),
        status_code,
    )


@app.route("/", methods=["GET", "POST"])
def index():
    """Render the single-page UI and handle prediction form or JSON submissions."""
    if request.method == "GET":
        return _render_page()

    wants_json = (
        request.is_json
        or request.accept_mimetypes.best == "application/json"
    )
    payload = request.get_json(silent=True) if request.is_json else request.form.to_dict()
    if payload is None:
        payload = {}

    encoded, errors, notes = validate_and_encode(payload)
    if errors or encoded is None:
        if wants_json:
            return jsonify({"ok": False, "errors": errors}), 400
        return _render_page(
            form_data=payload,
            errors=errors,
            notes=notes,
            status_code=400,
        )

    result = predict_passenger(encoded)
    if wants_json:
        return jsonify({"ok": True, "prediction": result, "notes": notes}), 200

    return _render_page(
        form_data=payload,
        result=result,
        notes=notes,
        status_code=200,
    )


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
