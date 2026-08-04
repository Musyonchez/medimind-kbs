from fastapi import FastAPI

from app.models.db import init_db
from app.routers import consultations, admin
from app.services.knowledge_base import reset_learned_knowledge
from app.services.seed import seed_database

app = FastAPI(title="MediMind - Clinical Decision Support System")


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    seed_database()
    reset_learned_knowledge()


app.include_router(consultations.router)
app.include_router(admin.router)
