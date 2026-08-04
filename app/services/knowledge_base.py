"""Loads the externally-stored knowledge base (JSON) at startup.

Adding a new disease only requires editing the JSON files below —
no code changes to the inference engine are needed.

Also implements the interview/elicitation knowledge acquisition method
described in docs/08-knowledge-acquisition-gap-fix.md: doctors can propose
a symptom that isn't in the KB yet while running a consultation
(`propose_symptom`), and a reviewer promotes it via the /admin/acquisition
screen (`approve_candidate` / `reject_candidate`).

`symptoms.json`/`rules.json` are the committed, hand-authored knowledge base
and are never written to by the app. Approved candidates are appended to
`learned_symptoms.json`/`learned_rules.json` instead — a separate overlay
that `get_symptoms()`/`get_rules()` merge in at read time. Like consultations
(see `docs/06-seed-data.md`), the overlay and the pending-candidate queue are
wiped on every app startup (`reset_learned_knowledge()`, called from
`app/main.py`) — a promotion is real and usable for the rest of that run, but
doesn't survive a restart. This keeps the demo/marking environment
reproducible and means testing this feature can never accidentally pollute
the committed knowledge base.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

from app.models.schemas import Symptom, Disease, Rule, CandidateSymptom

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _read_json(filename: str) -> dict:
    return json.loads((DATA_DIR / filename).read_text(encoding="utf-8"))


def _write_json(filename: str, data: dict) -> None:
    (DATA_DIR / filename).write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )


@lru_cache
def get_symptoms() -> list[Symptom]:
    base = _read_json("symptoms.json")["symptoms"]
    learned = _read_json("learned_symptoms.json")["symptoms"]
    return [Symptom(**s) for s in base + learned]


@lru_cache
def get_diseases() -> list[Disease]:
    raw = _read_json("diseases.json")
    return [Disease(**d) for d in raw["diseases"]]


@lru_cache
def get_rules() -> list[Rule]:
    base = _read_json("rules.json")["rules"]
    learned = _read_json("learned_rules.json")["rules"]
    return [Rule(**r) for r in base + learned]


def get_disease_by_id(disease_id: str) -> Disease | None:
    return next((d for d in get_diseases() if d.id == disease_id), None)


def get_symptoms_by_category() -> dict[str, list[Symptom]]:
    grouped: dict[str, list[Symptom]] = {}
    for symptom in get_symptoms():
        grouped.setdefault(symptom.category, []).append(symptom)
    return grouped


def _slugify(label: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", label.strip().lower()).strip("_")
    return slug or "symptom"


def _unique_id(base_id: str, taken: set[str]) -> str:
    if base_id not in taken:
        return base_id
    n = 2
    while f"{base_id}_{n}" in taken:
        n += 1
    return f"{base_id}_{n}"


@lru_cache
def get_candidate_symptoms() -> list[CandidateSymptom]:
    raw = _read_json("candidate_symptoms.json")
    return [CandidateSymptom(**c) for c in raw["candidates"]]


def propose_symptom(
    label: str, category: str, source_consultation_id: int | None = None
) -> CandidateSymptom:
    """Capture a symptom a doctor typed but that isn't in the KB yet.

    This is the acquisition *event* — new candidate knowledge entering the
    system from real usage, reviewed and promoted via /admin/acquisition.
    """
    taken = {s.id for s in get_symptoms()} | {c.id for c in get_candidate_symptoms()}
    candidate = CandidateSymptom(
        id=_unique_id(_slugify(label), taken),
        label=label.strip(),
        category=category.strip() or "general",
        source_consultation_id=source_consultation_id,
    )

    raw = _read_json("candidate_symptoms.json")
    raw["candidates"].append(candidate.model_dump())
    _write_json("candidate_symptoms.json", raw)
    get_candidate_symptoms.cache_clear()
    return candidate


def reject_candidate(candidate_id: str) -> None:
    raw = _read_json("candidate_symptoms.json")
    raw["candidates"] = [c for c in raw["candidates"] if c["id"] != candidate_id]
    _write_json("candidate_symptoms.json", raw)
    get_candidate_symptoms.cache_clear()


def approve_candidate(candidate_id: str, disease_id: str, weight: float) -> None:
    """Promote a reviewed candidate into the live knowledge base for the
    rest of this run.

    Appends the symptom to learned_symptoms.json (if not already present)
    and links it to `disease_id` with `weight` as a new rule in
    learned_rules.json — never touching the committed symptoms.json/
    rules.json — then clears the caches so the inference engine sees it
    immediately, no restart needed. Reset on the next app startup, same as
    consultations.
    """
    candidates = get_candidate_symptoms()
    candidate = next((c for c in candidates if c.id == candidate_id), None)
    if candidate is None:
        raise ValueError(f"No candidate symptom with id {candidate_id!r}")
    if get_disease_by_id(disease_id) is None:
        raise ValueError(f"No disease with id {disease_id!r} — refusing to link a rule to it")

    learned_symptoms = _read_json("learned_symptoms.json")
    already_known = candidate.id in {s.id for s in get_symptoms()}
    if not already_known:
        learned_symptoms["symptoms"].append(
            {"id": candidate.id, "label": candidate.label, "category": candidate.category}
        )
        _write_json("learned_symptoms.json", learned_symptoms)

    learned_rules = _read_json("learned_rules.json")
    existing_ids = {r.id for r in get_rules()}
    learned_rules["rules"].append(
        {
            "id": _unique_id(f"R_{candidate.id}", existing_ids),
            "symptom": candidate.id,
            "disease": disease_id,
            "weight": weight,
        }
    )
    _write_json("learned_rules.json", learned_rules)

    reject_candidate(candidate_id)  # removes it from the pending queue
    get_symptoms.cache_clear()
    get_rules.cache_clear()


def reset_learned_knowledge() -> None:
    """Wipes everything acquired during the previous run: promoted
    symptoms/rules and the pending-candidate queue. Called on every app
    startup, same reasoning as `reset_consultations()` in db.py — keeps
    the demo/marking environment reproducible and means this feature can
    never leave stray test data behind. The committed symptoms.json/
    rules.json are untouched."""
    _write_json("learned_symptoms.json", {"symptoms": []})
    _write_json("learned_rules.json", {"rules": []})
    _write_json("candidate_symptoms.json", {"candidates": []})
    get_symptoms.cache_clear()
    get_rules.cache_clear()
    get_candidate_symptoms.cache_clear()
