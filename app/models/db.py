"""SQLite persistence for patient consultations, via SQLModel."""
import json
from datetime import datetime

from sqlmodel import SQLModel, Field, Session, create_engine, select

DATABASE_URL = "sqlite:///./medimind.db"
engine = create_engine(DATABASE_URL, echo=False)


class Consultation(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    patient_name: str
    patient_age: int
    symptoms_json: str  # JSON-encoded list of symptom ids observed
    top_disease_id: str
    top_disease_label: str
    top_confidence: float
    doctor_final_diagnosis: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)

    @property
    def symptoms(self) -> list[str]:
        return json.loads(self.symptoms_json)


def init_db() -> None:
    SQLModel.metadata.create_all(engine)


def get_session() -> Session:
    return Session(engine)


def save_consultation(
    patient_name: str,
    patient_age: int,
    symptoms: list[str],
    top_disease_id: str,
    top_disease_label: str,
    top_confidence: float,
) -> Consultation:
    consultation = Consultation(
        patient_name=patient_name,
        patient_age=patient_age,
        symptoms_json=json.dumps(symptoms),
        top_disease_id=top_disease_id,
        top_disease_label=top_disease_label,
        top_confidence=top_confidence,
    )
    with get_session() as session:
        session.add(consultation)
        session.commit()
        session.refresh(consultation)
        return consultation


def get_consultation(consultation_id: int) -> Consultation | None:
    with get_session() as session:
        return session.get(Consultation, consultation_id)


def list_recent_consultations(limit: int = 20) -> list[Consultation]:
    with get_session() as session:
        statement = select(Consultation).order_by(Consultation.created_at.desc()).limit(limit)
        return list(session.exec(statement))


def list_consultations_by_disease(disease_id: str, limit: int = 20) -> list[Consultation]:
    """Consultations whose top diagnosis was `disease_id`, most recent
    first. A small building block for a future "cases of X" view — see
    `03-roy-inference-engine-and-backend.md`'s suggested-commits list."""
    with get_session() as session:
        statement = (
            select(Consultation)
            .where(Consultation.top_disease_id == disease_id)
            .order_by(Consultation.created_at.desc())
            .limit(limit)
        )
        return list(session.exec(statement))


def record_final_diagnosis(consultation_id: int, diagnosis: str) -> None:
    with get_session() as session:
        consultation = session.get(Consultation, consultation_id)
        if consultation is not None:
            consultation.doctor_final_diagnosis = diagnosis
            session.add(consultation)
            session.commit()


def reset_consultations() -> None:
    """Wipes all consultations. Called on every app startup before
    reseeding, so ad-hoc consultations created during a previous run
    don't linger — see docs/06-seed-data.md."""
    with get_session() as session:
        for consultation in session.exec(select(Consultation)).all():
            session.delete(consultation)
        session.commit()
