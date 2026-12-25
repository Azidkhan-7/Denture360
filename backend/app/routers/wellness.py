from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import EducationalContent, FavoriteMessage, MoodLog, PositivityMessage, User
from app.schemas.platform import MoodLogCreate
from app.services.permissions import get_current_user

router = APIRouter(tags=["Education & Positivity"])


@router.get("/education")
def list_education(
    category: str | None = Query(default=None),
    component_key: str | None = Query(default=None),
    language: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    q = db.query(EducationalContent).filter(EducationalContent.is_published.is_(True))
    if category:
        q = q.filter(EducationalContent.category == category)
    if component_key:
        q = q.filter(EducationalContent.component_key == component_key)
    if language:
        q = q.filter(EducationalContent.language == language)
    rows = q.order_by(EducationalContent.category.asc(), EducationalContent.title.asc()).all()
    return [
        {
            "id": r.id,
            "slug": r.slug,
            "category": r.category,
            "component_key": r.component_key,
            "language": r.language,
            "title": r.title,
            "summary": r.summary,
            "body": r.body,
            "disclaimer": r.disclaimer,
            "reading_minutes": r.reading_minutes,
        }
        for r in rows
    ]


@router.get("/positivity/today")
def get_today_positivity(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    messages = (
        db.query(PositivityMessage)
        .filter(PositivityMessage.is_active.is_(True))
        .order_by(PositivityMessage.day_index.asc())
        .all()
    )
    if not messages:
        return {"today": None, "messages": [], "favorite_ids": [], "recent_moods": []}

    day_of_year = date.today().timetuple().tm_yday
    today_msg = messages[day_of_year % len(messages)]
    fav_ids = [
        f.positivity_message_id
        for f in db.query(FavoriteMessage).filter(FavoriteMessage.user_id == current_user.id).all()
    ]
    moods = (
        db.query(MoodLog)
        .filter(MoodLog.user_id == current_user.id)
        .order_by(MoodLog.created_at.desc())
        .limit(7)
        .all()
    )

    def _ser(m: PositivityMessage) -> dict:
        return {
            "id": m.id,
            "day_index": m.day_index,
            "message_en": m.message_en,
            "message_hi": m.message_hi,
            "message_mr": m.message_mr,
            "theme": m.theme,
            "is_favorite": m.id in fav_ids,
        }

    return {
        "today": _ser(today_msg),
        "messages": [_ser(m) for m in messages],
        "favorite_ids": fav_ids,
        "recent_moods": [
            {"id": m.id, "mood": m.mood, "note": m.note, "log_date": m.log_date.isoformat()}
            for m in moods
        ],
    }


@router.post("/positivity/{message_id}/favorite")
def toggle_favorite(
    message_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    msg = db.get(PositivityMessage, message_id)
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found.")
    existing = (
        db.query(FavoriteMessage)
        .filter(
            FavoriteMessage.user_id == current_user.id,
            FavoriteMessage.positivity_message_id == message_id,
        )
        .first()
    )
    if existing:
        db.delete(existing)
        db.commit()
        return {"id": message_id, "is_favorite": False}
    db.add(FavoriteMessage(user_id=current_user.id, positivity_message_id=message_id))
    db.commit()
    return {"id": message_id, "is_favorite": True}


@router.post("/positivity/mood", status_code=status.HTTP_201_CREATED)
def log_mood(
    payload: MoodLogCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = MoodLog(
        user_id=current_user.id,
        mood=payload.mood,
        note=payload.note,
        log_date=date.today(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"id": row.id, "mood": row.mood, "note": row.note, "log_date": row.log_date.isoformat()}
