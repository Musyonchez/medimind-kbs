"""Seeds the database with demonstration consultations on every app
startup. Edit app/data/seed_consultations.json to change what shows up
on the dashboard — see docs/06-seed-data.md for the full guide.

Runs on every startup (not just first run): existing consultations are
wiped and reloaded from the seed file each time, so the demo dataset
always matches the source file and ad-hoc consultations created while
testing don't linger between runs.
"""
import json
from pathlib import Path

from app.models.db import reset_consultations, save_consultation, record_final_diagnosis
from app.services.inference_engine import forward_chain

SEED_FILE = Path(__file__).resolve().parent.parent / "data" / "seed_consultations.json"


def seed_database() -> None:
    reset_consultations()
    raw = json.loads(SEED_FILE.read_text())

    for entry in raw["consultations"]:
        symptoms = entry["symptoms"]
        top = forward_chain(set(symptoms))[0]

        consultation = save_consultation(
            patient_name=entry["patient_name"],
            patient_age=entry["patient_age"],
            symptoms=symptoms,
            top_disease_id=top.disease_id,
            top_disease_label=top.disease_label,
            top_confidence=top.confidence,
        )

        final_diagnosis = entry.get("final_diagnosis")
        if final_diagnosis:
            record_final_diagnosis(consultation.id, final_diagnosis)
