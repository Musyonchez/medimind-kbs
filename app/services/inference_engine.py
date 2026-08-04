"""Hybrid inference engine: forward chaining (primary) + backward chaining
(goal-driven confirm/rule-out mode). See docs/03-inference-engine.md.
"""
from app.models.schemas import DiagnosisResult, GoalResult, TraceStep
from app.services.knowledge_base import get_diseases, get_rules, get_disease_by_id

STRONG_THRESHOLD = 0.7
POSSIBLE_THRESHOLD = 0.4


def _band(confidence: float) -> str:
    """Convert a confidence score into a diagnostic confidence band."""
    if confidence >= STRONG_THRESHOLD:
        return "strong"
    if confidence >= POSSIBLE_THRESHOLD:
        return "possible"
    return "unlikely"


def forward_chain(observed_symptoms: set[str]) -> list[DiagnosisResult]:
    """Data-driven reasoning: given observed symptoms (facts), infer which
    diseases (conclusions) they support, ranked by normalized confidence.
    """
    rules = get_rules()
    scores: dict[str, float] = {}
    max_scores: dict[str, float] = {}
    traces: dict[str, list[TraceStep]] = {}

    for disease in get_diseases():
        scores[disease.id] = 0.0
        max_scores[disease.id] = 0.0
        traces[disease.id] = []

    for rule in rules:
        max_scores[rule.disease] += rule.weight
        if rule.symptom in observed_symptoms:
            scores[rule.disease] += rule.weight
            traces[rule.disease].append(
                TraceStep(rule_id=rule.id, symptom=rule.symptom, weight=rule.weight)
            )

    results = []
    diseases = get_diseases()
    for disease in diseases:
        max_score = max_scores[disease.id]
        confidence = round(scores[disease.id] / max_score, 2) if max_score else 0.0
        trace = traces[disease.id]
        results.append(
            DiagnosisResult(
                disease_id=disease.id,
                disease_label=disease.label,
                confidence=confidence,
                band=_band(confidence),
                matched_symptoms=[t.symptom for t in trace],
                fired_rule_ids=[t.rule_id for t in trace],
                recommended_tests=disease.recommended_tests,
                treatment_note=disease.treatment_note,
                trace=trace,
                max_score=max_score,
            )
        )

    # Python's sort is stable, so diseases tied on confidence keep their
    # relative order from get_diseases() (i.e. their declaration order in
    # diseases.json) rather than being reordered arbitrarily.
    return sorted(results, key=lambda r: r.confidence, reverse=True)


def backward_chain(goal_disease_id: str, known_symptoms: dict[str, bool]) -> GoalResult:
    """Goal-driven reasoning: starting from a suspected diagnosis, ask only
    for the symptoms relevant to proving/disproving that specific goal.
    """
    relevant_rules = [r for r in get_rules() if r.disease == goal_disease_id]
    missing = [r.symptom for r in relevant_rules if r.symptom not in known_symptoms]

    if missing:
        return GoalResult(status="NEEDS_INPUT", ask_next=missing[0])

    score = sum(r.weight for r in relevant_rules if known_symptoms.get(r.symptom))
    max_score = sum(r.weight for r in relevant_rules)
    
    # Normalize the accumulated score to produce a confidence value between 0 and 1.
    confidence = round(score / max_score, 2) if max_score else 0.0

    verdict = "SUPPORTED" if confidence >= 0.5 else "NOT_SUPPORTED"
    return GoalResult(status=verdict, confidence=confidence)


def relevant_symptoms_for_disease(goal_disease_id: str) -> list[str]:
    return [r.symptom for r in get_rules() if r.disease == goal_disease_id]
