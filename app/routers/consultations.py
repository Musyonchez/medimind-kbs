import json
from pathlib import Path

from fastapi import APIRouter, Request, Form, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.models.db import (
    save_consultation,
    get_consultation,
    list_recent_consultations,
    list_consultations_by_disease,
    record_final_diagnosis,
)
from app.services.inference_engine import forward_chain, backward_chain
from app.services.knowledge_base import (
    get_symptoms_by_category,
    get_diseases,
    get_disease_by_id,
    get_symptoms,
    propose_symptom,
)

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))


@router.get("/")
def dashboard(request: Request):
    consultations = list_recent_consultations()
    return templates.TemplateResponse(
        request, "dashboard.html", {"consultations": consultations}
    )


@router.get("/consultations/new")
def new_consultation_form(request: Request):
    return templates.TemplateResponse(
        request,
        "new_consultation.html",
        {
            "symptom_groups": get_symptoms_by_category(),
            "existing_categories": sorted(get_symptoms_by_category().keys()),
        },
    )


@router.post("/consultations/new")
def submit_consultation(
    request: Request,
    patient_name: str = Form(...),
    patient_age: int = Form(...),
    symptoms: list[str] = Form([]),
    new_symptom_label: str = Form(""),
    new_symptom_category: str = Form(""),
    new_symptom_category_other: str = Form(""),
):
    if patient_age < 0:
        raise HTTPException(status_code=422, detail="patient_age cannot be negative")

    results = forward_chain(set(symptoms))
    top = results[0]
    consultation = save_consultation(
        patient_name=patient_name,
        patient_age=patient_age,
        symptoms=symptoms,
        top_disease_id=top.disease_id,
        top_disease_label=top.disease_label,
        top_confidence=top.confidence,
    )

    if new_symptom_label.strip():
        # A typed new category always wins over the dropdown pick — lets
        # someone introduce a category that doesn't exist yet.
        category = new_symptom_category_other.strip() or new_symptom_category
        propose_symptom(
            label=new_symptom_label,
            category=category,
            source_consultation_id=consultation.id,
        )

    return RedirectResponse(url=f"/consultations/{consultation.id}/result", status_code=303)


@router.get("/consultations/{consultation_id}/result")
def view_result(request: Request, consultation_id: int):
    consultation = get_consultation(consultation_id)
    results = forward_chain(set(consultation.symptoms))
    symptom_labels = {s.id: s.label for s in get_symptoms()}

    # Fed to the client-side "replay reasoning" animation and the
    # read-aloud button — trace/max_score let the UI recompute the exact
    # same running confidence the server already computed, step by step.
    reasoning_data = {
        "symptom_labels": symptom_labels,
        "diseases": {
            r.disease_id: {
                "label": r.disease_label,
                "confidence": r.confidence,
                "band": r.band,
                "max_score": r.max_score,
                "trace": [t.model_dump() for t in r.trace],
            }
            for r in results
        },
    }

    return templates.TemplateResponse(
        request,
        "result.html",
        {
            "consultation": consultation,
            "results": results,
            "symptom_labels": symptom_labels,
            "diseases": get_diseases(),
            "reasoning_data_json": json.dumps(reasoning_data),
        },
    )


@router.get("/consultations/by-disease/{disease_id}")
def consultations_by_disease(disease_id: str):
    """JSON list of consultations whose top diagnosis was `disease_id` —
    a building block for a future "cases of X" view, not a full page
    (that's a frontend concern)."""
    consultations = list_consultations_by_disease(disease_id)
    return [
        {
            "id": c.id,
            "patient_name": c.patient_name,
            "top_confidence": c.top_confidence,
            "created_at": c.created_at.isoformat(),
        }
        for c in consultations
    ]


@router.post("/consultations/{consultation_id}/record-diagnosis")
def record_diagnosis(consultation_id: int, final_diagnosis: str = Form(...)):
    record_final_diagnosis(consultation_id, final_diagnosis)
    return RedirectResponse(url=f"/consultations/{consultation_id}/result", status_code=303)


def _goal_check_context(consultation, disease_id: str, known: dict[str, bool]):
    result = backward_chain(disease_id, known)
    disease = get_disease_by_id(disease_id)

    ask_symptom = None
    if result.status == "NEEDS_INPUT":
        symptom_labels = {s.id: s.label for s in get_symptoms()}
        ask_symptom = {"id": result.ask_next, "label": symptom_labels.get(result.ask_next, result.ask_next)}

    return {
        "consultation": consultation,
        "disease": disease,
        "result": result,
        "ask_symptom": ask_symptom,
        "known_json": json.dumps(known),
    }


@router.get("/consultations/{consultation_id}/check/{disease_id}")
def goal_check_form(request: Request, consultation_id: int, disease_id: str):
    consultation = get_consultation(consultation_id)
    known: dict[str, bool] = {s: True for s in consultation.symptoms}
    context = _goal_check_context(consultation, disease_id, known)
    return templates.TemplateResponse(request, "goal_check.html", context)


@router.post("/consultations/{consultation_id}/check/{disease_id}")
def goal_check_answer(
    request: Request,
    consultation_id: int,
    disease_id: str,
    symptom_id: str = Form(...),
    present: bool = Form(...),
    known_json: str = Form("{}"),
):
    consultation = get_consultation(consultation_id)
    known: dict[str, bool] = json.loads(known_json)
    known[symptom_id] = present

    context = _goal_check_context(consultation, disease_id, known)
    return templates.TemplateResponse(request, "goal_check.html", context)
