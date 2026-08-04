"""The 7 test cases from docs/03-inference-engine.md."""
from app.services.inference_engine import forward_chain


def top_disease(symptoms: set[str]) -> str:
    return forward_chain(symptoms)[0].disease_id


def test_classic_malaria():
    result = top_disease({"chills", "sweating_cyclic", "headache", "fever"})
    assert result == "malaria"


def test_classic_typhoid():
    result = top_disease({"fever", "rose_spots", "abdominal_pain", "constipation"})
    assert result == "typhoid"


def test_classic_flu():
    result = top_disease({"fever", "myalgia", "sore_throat", "coryza"})
    assert result == "flu"


def test_classic_covid19():
    result = top_disease({"loss_smell_taste", "cough_dry", "sob", "fever"})
    assert result == "covid19"


def test_classic_pneumonia():
    result = top_disease({"crackles_on_auscultation", "cough_productive", "chest_pain", "sob"})
    assert result == "pneumonia"


def test_ambiguous_overlap_gives_low_confidence():
    results = forward_chain({"fever", "fatigue"})
    assert all(r.confidence < 0.5 for r in results)


def test_no_symptoms_gives_zero_confidence():
    results = forward_chain(set())
    assert all(r.confidence == 0.0 for r in results)


def test_tie_breaks_by_diseases_json_declaration_order():
    # "fever" alone ties malaria and typhoid at 0.18 confidence (and flu
    # with pneumonia at 0.15) — locks in that Python's stable sort keeps
    # them in diseases.json's declared order rather than reordering ties
    # arbitrarily (see the comment in forward_chain).
    results = forward_chain({"fever"})
    by_id = {r.disease_id: r.confidence for r in results}
    assert by_id["malaria"] == by_id["typhoid"]

    order = [r.disease_id for r in results]
    assert order.index("malaria") < order.index("typhoid")
