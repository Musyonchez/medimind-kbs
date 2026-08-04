"""Covers the propose -> approve/reject knowledge acquisition mechanism
in app/services/knowledge_base.py. See docs/08-knowledge-acquisition-gap-fix.md.
"""
import pytest

from app.services.knowledge_base import (
    propose_symptom,
    approve_candidate,
    reject_candidate,
    reset_learned_knowledge,
    get_symptoms,
    get_rules,
)


@pytest.fixture(autouse=True)
def _clean_learned_knowledge():
    # These tests write to the same JSON overlay files the running app
    # uses, so make sure every test starts and ends on a clean slate —
    # same reasoning as reset_learned_knowledge() being called on every
    # app startup (docs/06-seed-data.md).
    reset_learned_knowledge()
    yield
    reset_learned_knowledge()


def test_approve_candidate_rejects_unknown_disease_id():
    candidate = propose_symptom(label="Test symptom", category="general")
    with pytest.raises(ValueError):
        approve_candidate(candidate.id, disease_id="not_a_real_disease", weight=0.5)

    # The rejected approval must not have promoted anything or consumed
    # the pending candidate.
    assert candidate.id not in {s.id for s in get_symptoms()}
    reject_candidate(candidate.id)


def test_approve_candidate_promotes_with_a_valid_disease_id():
    candidate = propose_symptom(label="Test symptom 2", category="general")
    approve_candidate(candidate.id, disease_id="malaria", weight=0.5)

    assert candidate.id in {s.id for s in get_symptoms()}
    assert any(r.symptom == candidate.id and r.disease == "malaria" for r in get_rules())
