from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from src.backend.database import get_db
from src.backend.models import ReviewDB, UserDB
from src.backend.schemas import ReviewResponse, ReviewRequest
from src.backend.security import get_current_user, require_admin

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
def create_review(
    request: ReviewRequest,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    """Оставить отзыв (уходит на модерацию)"""
    db.add(ReviewDB(
        user_id=user.id,
        author_name=f"{user.first_name} {user.last_name}",
        text=request.text,
        rating=request.rating,
        status="PENDING"
    ))
    db.commit()
    return {"message": "Отзыв принят и отправлен на модерацию"}


@router.get("/admin/reviews", response_model=list[ReviewResponse])
def get_pending_reviews(
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    """Все отзывы на модерации"""
    return (
        db.query(ReviewDB)
        .filter(ReviewDB.status == "PENDING")
        .order_by(ReviewDB.created_at.desc())
        .all()
    )


@router.patch("/admin/reviews/{review_id}")
def moderate_review(
    review_id: int,
    action: str,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    """Принять (approve) или отклонить (reject) отзыв"""
    review = db.query(ReviewDB).filter(ReviewDB.id == review_id).first()
    if not review:
        raise HTTPException(status_code=404, detail="Отзыв не найден")
    if action not in ("approve", "reject"):
        raise HTTPException(status_code=400, detail="action должен быть approve или reject")
    review.status = "APPROVED" if action == "approve" else "REJECTED"
    db.commit()
    return {"message": f"Отзыв {'одобрен' if action == 'approve' else 'отклонён'}"}


@router.delete("/admin/reviews/{review_id}")
def delete_review(
    review_id: int,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_admin),
):
    review = db.query(ReviewDB).filter(ReviewDB.id == review_id).first()
    if review is None:
        raise HTTPException(status_code=404, detail="Отзыв не найден")
    db.delete(review)
    db.commit()
    return {"message": "Отзыв удалён"}
