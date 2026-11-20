from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import ReviewDB, UserDB
from src.backend.schemas import ReviewResponse, ReviewRequest

router = APIRouter(tags=["reviews"])


@router.get("/reviews", response_model=list[ReviewResponse])
def get_reviews(db: Session = Depends(get_db)):
    """Одобренные отзывы"""
    return (
        db.query(ReviewDB)
        .filter(ReviewDB.status == "APPROVED")
        .order_by(ReviewDB.created_at.desc())
        .all()
    )


@router.post("/reviews")
def create_review(request: ReviewRequest, db: Session = Depends(get_db)):
    """Оставить отзыв (уходит на модерацию)"""
    if request.rating < 1 or request.rating > 5:
        raise HTTPException(status_code=400, detail="Оценка должна быть от 1 до 5")

    author = request.author_name
    if not author and request.user_id:
        user = db.query(UserDB).filter(UserDB.id == request.user_id).first()
        if user:
            author = f"{user.first_name} {user.last_name}"

    db.add(ReviewDB(
        user_id=request.user_id,
        author_name=author,
        text=request.text,
        rating=request.rating,
        status="PENDING"
    ))
    db.commit()
    return {"message": "Отзыв принят и отправлен на модерацию"}


@router.get("/admin/reviews", response_model=list[ReviewResponse])
def get_pending_reviews(db: Session = Depends(get_db)):
    """Все отзывы на модерации"""
    return (
        db.query(ReviewDB)
        .filter(ReviewDB.status == "PENDING")
        .order_by(ReviewDB.created_at.desc())
        .all()
    )


@router.patch("/admin/reviews/{review_id}")
def moderate_review(review_id: int, action: str, db: Session = Depends(get_db)):
    """Принять (approve) или отклонить (reject) отзыв"""
    review = db.query(ReviewDB).filter(ReviewDB.id == review_id).first()
    if not review:
        raise HTTPException(status_code=404, detail="Отзыв не найден")
    if action not in ("approve", "reject"):
        raise HTTPException(status_code=400, detail="action должен быть approve или reject")
    review.status = "APPROVED" if action == "approve" else "REJECTED"
    db.commit()
    return {"message": f"Отзыв {'одобрен' if action == 'approve' else 'отклонён'}"}
