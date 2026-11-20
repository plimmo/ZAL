from fastapi import FastAPI
from src.backend.routers import (
    trainers, directions, promotions, memberships,
    classes, users, competitions, trial,
    reviews, attendance, notifications, balance,
)

app = FastAPI(title="ZAL API", version="2.0")


@app.get("/health")
def health_check():
    return {"status": "ok", "message": "ZAL API v2 is running"}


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
