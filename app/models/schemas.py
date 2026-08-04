"""Pydantic models for the knowledge base and inference results.

These describe the shape of facts and rules the KBS reasons over,
separate from the SQLite models in db.py which persist consultations.
"""
from pydantic import BaseModel


class Symptom(BaseModel):
    id: str
    label: str
    category: str


class Disease(BaseModel):
    id: str
    label: str
    recommended_tests: list[str]
    treatment_note: str


class Rule(BaseModel):
    id: str
    symptom: str
    disease: str
    weight: float


class CandidateSymptom(BaseModel):
    """A symptom proposed during a consultation, awaiting review before
    it's promoted into symptoms.json/rules.json (see 08-knowledge-acquisition-gap-fix.md)."""

    id: str
    label: str
    category: str
    source_consultation_id: int | None = None


class TraceStep(BaseModel):
    rule_id: str
    symptom: str
    weight: float


class DiagnosisResult(BaseModel):
    disease_id: str
    disease_label: str
    confidence: float
    band: str  # "strong" | "possible" | "unlikely"
    matched_symptoms: list[str]
    fired_rule_ids: list[str]
    recommended_tests: list[str]
    treatment_note: str
    trace: list[TraceStep] = []  # ordered rule firings, for the animated replay
    max_score: float = 0.0  # denominator used for confidence — lets the UI replay the running % live


class GoalResult(BaseModel):
    status: str  # "NEEDS_INPUT" | "SUPPORTED" | "NOT_SUPPORTED"
    ask_next: str | None = None
    confidence: float | None = None
