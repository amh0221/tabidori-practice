from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.domains.areas.router import router as areas_router
from app.domains.health.router import router as health_router
from app.domains.intake.router import router as intake_router

app = FastAPI(title="Tabidori API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(areas_router)
app.include_router(intake_router)
