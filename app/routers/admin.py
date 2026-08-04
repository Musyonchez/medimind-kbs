"""Knowledge acquisition review screen.

Implements the "review → promote" half of the interview/elicitation
acquisition method described in docs/08-knowledge-acquisition-gap-fix.md.
Candidate symptoms captured via the consultation form (see
knowledge_base.propose_symptom) are listed here for a reviewer to link to a
disease with a weight, which promotes them straight into the live
knowledge base (symptoms.json / rules.json) with no restart required.

Known scope limitation: none of these /admin routes are behind
authentication. That's a deliberate, documented trade-off for a course
demo (anyone with the URL can approve/reject candidates), not an
oversight — flagging it explicitly here for anyone extending this project
beyond the assignment, since it would need a real auth guard before any
production-adjacent use.
"""
from pathlib import Path

from fastapi import APIRouter, Request, Form
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.models.db import list_recent_consultations
from app.services.knowledge_base import (
    get_candidate_symptoms,
    get_diseases,
    get_symptoms,
    get_rules,
    approve_candidate,
    reject_candidate,
)

router = APIRouter(prefix="/admin")
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent.parent / "templates"))


@router.get("/acquisition")
def acquisition_screen(request: Request):
    return templates.TemplateResponse(
        request,
        "admin_acquisition.html",
        {"candidates": get_candidate_symptoms(), "diseases": get_diseases()},
    )


@router.post("/acquisition/{candidate_id}/approve")
def approve(candidate_id: str, disease_id: str = Form(...), weight: float = Form(...)):
    approve_candidate(candidate_id, disease_id, weight)
    return RedirectResponse(url="/admin/acquisition", status_code=303)


@router.post("/acquisition/{candidate_id}/reject")
def reject(candidate_id: str):
    reject_candidate(candidate_id)
    return RedirectResponse(url="/admin/acquisition", status_code=303)


@router.get("/data")
def data_browser(request: Request):
    """Read-only view of the live knowledge base + case history.

    Everything here is read fresh from app/data/*.json and the database on
    each request — nothing is cached or written by this page — so anything
    promoted via /admin/acquisition, or any consultation run during this
    session, shows up immediately, and nothing added here outlives a
    restart any differently than it already would (seeded consultations
    still reset on startup; symptoms/rules only change when explicitly
    promoted, same as always — see docs/06-seed-data.md).
    """
    symptoms = get_symptoms()
    symptom_labels = {s.id: s.label for s in symptoms}
    diseases = get_diseases()
    rules_by_disease: dict[str, list] = {d.id: [] for d in diseases}
    for rule in get_rules():
        rules_by_disease.setdefault(rule.disease, []).append(rule)

    return templates.TemplateResponse(
        request,
        "admin_data.html",
        {
            "symptoms": symptoms,
            "symptom_labels": symptom_labels,
            "diseases": diseases,
            "rules_by_disease": rules_by_disease,
            "consultations": list_recent_consultations(),
            "pending_count": len(get_candidate_symptoms()),
        },
    )
