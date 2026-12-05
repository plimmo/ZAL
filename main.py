from contextlib import asynccontextmanager

from fastapi import FastAPI
from src.backend.routers import (
    trainers, directions, promotions, memberships,
    classes, users, competitions, trial,
    reviews, attendance, notifications, balance, auth, goals, admin,
    support,
)
from src.backend.bootstrap import bootstrap_admin_from_env
from src.backend.security import validate_auth_config


@asynccontextmanager
async def lifespan(app: FastAPI):
    validate_auth_config()
    bootstrap_admin_from_env()
    yield


app = FastAPI(title="ZAL API", version="1.0", lifespan=lifespan)


@app.get("/health")
def health_check():
    return {"status": "ok", "message": "ZAL API v1 is running"}


app.include_router(trainers.router)
app.include_router(directions.router)
app.include_router(promotions.router)
app.include_router(memberships.router)
app.include_router(classes.router)
app.include_router(users.router)
app.include_router(competitions.router)
app.include_router(trial.router)
app.include_router(reviews.router)
app.include_router(attendance.router)
app.include_router(notifications.router)
app.include_router(balance.router)
app.include_router(auth.router)
app.include_router(goals.router)
app.include_router(admin.router)
app.include_router(support.router)
