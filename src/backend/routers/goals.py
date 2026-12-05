from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from src.backend.database import get_db
from src.backend.models import TrainingGoalDB, TrainingGoalProgressDB, UserDB, utcnow
from src.backend.schemas import (
    GoalCreateRequest,
    GoalProgressRequest,
    GoalProgressResponse,
    GoalResponse,
    GoalUpdateRequest,
)
from src.backend.security import get_current_user

router = APIRouter(prefix="/goals", tags=["goals"])


def _goal_payload(goal: TrainingGoalDB, db: Session) -> dict:
    latest = (
        db.query(TrainingGoalProgressDB)
        .filter(TrainingGoalProgressDB.goal_id == goal.id)
        .order_by(TrainingGoalProgressDB.recorded_at.desc(), TrainingGoalProgressDB.id.desc())
        .first()
    )
    return {
        "id": goal.id,
        "title": goal.title,
        "exercise": goal.exercise,
        "target_value": float(goal.target_value),
        "unit": goal.unit,
        "target_date": goal.target_date.isoformat() if goal.target_date else None,
        "status": goal.status,
        "current_value": float(latest.value) if latest else None,
        "created_at": goal.created_at,
    }


def _progress_payload(progress: TrainingGoalProgressDB) -> dict:
    return {
        "id": progress.id,
        "goal_id": progress.goal_id,
        "value": float(progress.value),
        "note": progress.note,
        "recorded_at": progress.recorded_at,
    }


@router.get("", response_model=list[GoalResponse])
def list_goals(
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    goals = db.query(TrainingGoalDB).filter(
        TrainingGoalDB.user_id == user.id
    ).order_by(TrainingGoalDB.created_at.desc()).all()
    return [_goal_payload(goal, db) for goal in goals]


@router.post("", status_code=201, response_model=GoalResponse)
def create_goal(
    request: GoalCreateRequest,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    target_date = None
    if request.target_date:
        try:
            target_date = date.fromisoformat(request.target_date)
        except ValueError:
            raise HTTPException(status_code=400, detail="target_date должен быть в формате YYYY-MM-DD")
        if target_date < date.today():
            raise HTTPException(status_code=400, detail="Дата цели не может быть в прошлом")

    goal = TrainingGoalDB(
        user_id=user.id,
        title=request.title.strip(),
        exercise=request.exercise.strip(),
        target_value=Decimal(str(request.target_value)),
        unit=request.unit.strip(),
        target_date=target_date,
    )
    db.add(goal)
    db.commit()
    db.refresh(goal)
    return _goal_payload(goal, db)


@router.patch("/{goal_id}", response_model=GoalResponse)
def update_goal(
    goal_id: int,
    request: GoalUpdateRequest,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    goal = db.query(TrainingGoalDB).filter(
        TrainingGoalDB.id == goal_id,
        TrainingGoalDB.user_id == user.id,
        TrainingGoalDB.status == "ACTIVE",
    ).first()
    if goal is None:
        raise HTTPException(status_code=404, detail="Активная цель не найдена")

    updates = request.model_dump(exclude_unset=True)
    if "target_date" in updates and updates["target_date"] is not None:
        try:
            target_date = date.fromisoformat(updates["target_date"])
        except ValueError:
            raise HTTPException(status_code=400, detail="target_date должен быть в формате YYYY-MM-DD")
        if target_date < date.today():
            raise HTTPException(status_code=400, detail="Дата цели не может быть в прошлом")
        updates["target_date"] = target_date
    if "target_value" in updates and updates["target_value"] is not None:
        updates["target_value"] = Decimal(str(updates["target_value"]))

    for field, value in updates.items():
        setattr(goal, field, value)

    latest = (
        db.query(TrainingGoalProgressDB)
        .filter(TrainingGoalProgressDB.goal_id == goal.id)
        .order_by(TrainingGoalProgressDB.recorded_at.desc(), TrainingGoalProgressDB.id.desc())
        .first()
    )
    if latest and latest.value >= goal.target_value:
        goal.status = "COMPLETED"

    db.commit()
    db.refresh(goal)
    return _goal_payload(goal, db)


@router.get("/{goal_id}/progress", response_model=list[GoalProgressResponse])
def get_goal_progress(
    goal_id: int,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    goal = db.query(TrainingGoalDB).filter(
        TrainingGoalDB.id == goal_id,
        TrainingGoalDB.user_id == user.id,
    ).first()
    if goal is None:
        raise HTTPException(status_code=404, detail="Цель не найдена")
    rows = (
        db.query(TrainingGoalProgressDB)
        .filter(TrainingGoalProgressDB.goal_id == goal.id)
        .order_by(TrainingGoalProgressDB.recorded_at.desc())
        .all()
    )
    return [_progress_payload(row) for row in rows]


@router.post("/{goal_id}/progress", status_code=201, response_model=GoalProgressResponse)
def add_goal_progress(
    goal_id: int,
    request: GoalProgressRequest,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    goal = db.query(TrainingGoalDB).filter(
        TrainingGoalDB.id == goal_id,
        TrainingGoalDB.user_id == user.id,
        TrainingGoalDB.status == "ACTIVE",
    ).first()
    if goal is None:
        raise HTTPException(status_code=404, detail="Активная цель не найдена")

    progress = TrainingGoalProgressDB(
        goal_id=goal.id,
        value=Decimal(str(request.value)),
        note=request.note.strip() if request.note else None,
        recorded_at=utcnow(),
    )
    db.add(progress)
    if Decimal(str(request.value)) >= goal.target_value:
        goal.status = "COMPLETED"
    db.commit()
    db.refresh(progress)
    return _progress_payload(progress)


@router.delete("/{goal_id}", status_code=204)
def delete_goal(
    goal_id: int,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    goal = db.query(TrainingGoalDB).filter(
        TrainingGoalDB.id == goal_id,
        TrainingGoalDB.user_id == user.id,
    ).first()
    if goal is None:
        raise HTTPException(status_code=404, detail="Цель не найдена")
    db.delete(goal)
    db.commit()
