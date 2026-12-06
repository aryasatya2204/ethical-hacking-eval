from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import require_admin
from ..models import QueryLog, User
from ..schemas import LogPage, StatsOut

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/stats", response_model=StatsOut)
def stats(db: Session = Depends(get_db)):
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    return StatsOut(
        total_questions=db.scalar(select(func.count(QueryLog.id))) or 0,
        total_users=db.scalar(select(func.count(User.id)).where(User.role == "user")) or 0,
        questions_today=db.scalar(select(func.count(QueryLog.id)).where(QueryLog.created_at >= today)) or 0,
    )


@router.get("/logs", response_model=LogPage)
def logs(page: int = Query(1, ge=1), page_size: int = Query(15, ge=1, le=50), db: Session = Depends(get_db)):
    total = db.scalar(select(func.count(QueryLog.id))) or 0
    rows = db.scalars(
        select(QueryLog).order_by(QueryLog.id.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    # LogOut tidak memuat user_id -> pertanyaan tampil anonim
    return LogPage(total=total, page=page, page_size=page_size, items=rows)
