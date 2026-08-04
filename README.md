# MediMind — Medical Diagnosis Expert System

A rule-based Knowledge-Based System (KBS) that helps a **doctor** enter a
patient's observed symptoms and receive a ranked, explained differential
diagnosis across five common illnesses: Malaria, Typhoid Fever, Influenza,
COVID-19, and Pneumonia.

> **Decision-support tool for licensed clinicians only. Not a substitute for
> clinical judgment or a validated diagnostic device.**

## Knowledge Acquisition Process

Two acquisition methods:

1. **Documentary** — symptom-to-disease weights were derived from publicly
   available clinical references (WHO fact sheets, CDC symptom guides) for
   each of the five diseases, cross-checked to distinguish high-signal
   (discriminating) symptoms from low-signal (common) ones, then reviewed by
   a second group member. References used per disease:
   - **Malaria** — WHO, [Malaria fact sheet](https://www.who.int/news-room/fact-sheets/detail/malaria)
   - **Typhoid Fever** — CDC, [Typhoid Fever: Symptoms](https://www.cdc.gov/typhoid-fever/signs-symptoms/index.html)
   - **Influenza** — CDC, [Flu Symptoms & Complications](https://www.cdc.gov/flu/symptoms/index.html)
   - **COVID-19** — CDC, [Symptoms of COVID-19](https://www.cdc.gov/covid/signs-symptoms/index.html)
   - **Pneumonia** — WHO, [Pneumonia fact sheet](https://www.who.int/news-room/fact-sheets/detail/pneumonia)
2. **Interview/elicitation** — while running a consultation, a doctor can
   propose a symptom that isn't in the knowledge base yet (New Consultation
   → "Symptom not listed?"). It's queued as a candidate and reviewed on the
   **Knowledge Acquisition** screen (`/admin/acquisition`), where linking it
   to a disease with a weight promotes it into the live session — no restart
   needed to use it. Promotions live in `learned_symptoms.json`/
   `learned_rules.json`, a separate overlay merged in at read time; the
   committed `symptoms.json`/`rules.json` are never written to, and the
   overlay resets on the next app startup, same as consultations.

## Knowledge Representation

Production rules (`IF symptom THEN disease, weight w`) stored externally as
JSON in [`app/data/`](app/data/):

- `symptoms.json` — the fact vocabulary (20 symptoms/findings, grouped by category)
- `diseases.json` — the 5 diagnoses, with recommended tests and treatment notes
- `rules.json` — 25 weighted production rules linking symptoms to diseases

Adding a 6th disease requires only editing these JSON files — no code changes
to the inference engine.

## Inference Strategy

Hybrid engine (`app/services/inference_engine.py`):

- **Forward chaining** (`forward_chain`) — data-driven: given a set of
  observed symptoms, computes a normalized confidence score per disease and
  ranks all five, with a "why" trace (matched symptoms + rule IDs).
- **Backward chaining** (`backward_chain`) — goal-driven: given a suspected
  disease, asks only for the symptoms relevant to that goal until it can
  return SUPPORTED / NOT_SUPPORTED.

## Installation

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Visit `http://127.0.0.1:8000` — the doctor's dashboard. Interactive API docs
(FastAPI auto-generated) at `http://127.0.0.1:8000/docs`.

On every startup the app resets the database and reloads a fixed set of demo
consultations from [`app/data/seed_consultations.json`](app/data/seed_consultations.json),
covering all 5 diseases plus edge cases — any consultations you create by
hand through the UI are wiped on the next restart by design.

## User Guide (Doctor Workflow)

1. **Dashboard** (`/`) — list of recent consultations.
2. **New Consultation** (`/consultations/new`) — enter patient name/age, tick
   observed symptoms grouped by body system.
3. **Result** (`/consultations/{id}/result`) — ranked diagnoses with
   confidence bars, color bands (green = strong, amber = possible, grey =
   unlikely), matched symptoms, recommended tests, and treatment notes.
   Record your own final clinical decision alongside the system's suggestion.
4. **Confirm/rule out** (`/consultations/{id}/check/{disease_id}`) — pick a
   suspected diagnosis; the system asks only for missing relevant symptoms
   (backward chaining) and returns a supported/not-supported verdict.

The result page also has a **🔊 Read result aloud** button and a
**▶ Replay reasoning** button per disease (animates the rule-firing that
produced its confidence score), and the new-consultation form has an
optional **🎤 Speak symptoms** voice-input button — presentation layers on
top of the same rule-based engine, not a change to how diagnoses are
computed.

## Running Tests

```bash
pytest
```

Covers 7 scenarios: five "classic presentation" cases (one per disease), an
ambiguous-overlap case, and a no-symptoms case.

## Tech Stack

Python · FastAPI · Jinja2 · Tailwind CSS (CDN) · SQLModel/SQLite · pytest.
