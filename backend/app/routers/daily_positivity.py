"""Private, owner-isolated Daily Positivity API backed by Google Gemini + PostgreSQL.

Privacy & authorization:
- Every endpoint derives the owner strictly from the authenticated JWT (`get_current_user`).
- Never accepts user_id from frontend payloads.
- Doctors, caregivers, and admins cannot read any other user's gratitude journal,
  saved thoughts, mood check-ins, or personal progress.
- Journal text and mood notes are NEVER sent to Gemini and NEVER written to logs.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import (
    GratitudeJournalEntry,
    MoodLog,
    PositivityChallengeCompletion,
    PositivityGeneratedItem,
    PositivitySavedThought,
    User,
)
from app.schemas.daily_positivity import (
    GeneratePositivityRequest,
    GratitudeJournalCreate,
    GratitudeJournalUpdate,
    ReflectionMoodCreate,
)
from app.services.gemini_positivity import (
    DISCOMFORT_NOTICES,
    WELLNESS_DISCLAIMER,
    detect_dental_concern,
    generate_affirmation,
    generate_challenge,
    generate_gratitude_prompt,
    generate_thought,
)
from app.services.permissions import get_current_user

router = APIRouter(prefix="/daily-positivity", tags=["Daily Positivity"])

_GENERATORS = {
    "thought": generate_thought,
    "challenge": generate_challenge,
    "gratitude_prompt": generate_gratitude_prompt,
    "affirmation": generate_affirmation,
}

_MOOD_ORDER = ("very_happy", "happy", "okay", "low", "stressed")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _serialize_item(
    item: PositivityGeneratedItem,
    saved_ids: set[str],
    completed_map: dict[str, PositivityChallengeCompletion],
) -> dict:
    completion = completed_map.get(item.id)
    return {
        "id": item.id,
        "content_type": item.content_type,
        "language": item.language,
        "mood_context": item.mood_context,
        "preference_context": item.preference_context,
        "content_text": item.content_text,
        "challenge_title": item.challenge_title,
        "challenge_category": item.challenge_category,
        "source": item.source,
        "model_name": item.model_name,
        "safety_notice": item.safety_notice,
        "is_favorite": item.id in saved_ids,
        "is_completed": completion is not None,
        "completed_at": completion.completed_at.isoformat() if completion else None,
        "created_at": item.created_at.isoformat(),
    }


def _user_flags(db: Session, user_id: str) -> tuple[set[str], dict[str, PositivityChallengeCompletion]]:
    saved_ids = {
        r.generated_item_id
        for r in db.query(PositivitySavedThought.generated_item_id)
        .filter(PositivitySavedThought.user_id == user_id)
        .all()
    }
    completed_map = {
        r.generated_item_id: r
        for r in db.query(PositivityChallengeCompletion)
        .filter(PositivityChallengeCompletion.user_id == user_id)
        .all()
    }
    return saved_ids, completed_map


def _count_today_gemini_calls(db: Session, user_id: str) -> int:
    start_of_day = _utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    return (
        db.query(PositivityGeneratedItem.id)
        .filter(
            PositivityGeneratedItem.user_id == user_id,
            PositivityGeneratedItem.source == "gemini",
            PositivityGeneratedItem.created_at >= start_of_day,
        )
        .count()
    )


def _get_or_generate_item(
    db: Session,
    user: User,
    *,
    content_type: str,
    language: str,
    mood: Optional[str] = None,
    preference: Optional[str] = None,
    journey_stage: Optional[str] = None,
    refresh: bool = False,
) -> tuple[PositivityGeneratedItem, bool]:
    settings = get_settings()
    now = _utcnow()
    ttl = max(60, int(settings.GEMINI_CACHE_TTL_SECONDS))
    cutoff = now - timedelta(seconds=ttl)

    if not refresh:
        cached = (
            db.query(PositivityGeneratedItem)
            .filter(
                PositivityGeneratedItem.user_id == user.id,
                PositivityGeneratedItem.content_type == content_type,
                PositivityGeneratedItem.language == language,
                PositivityGeneratedItem.created_at >= cutoff,
            )
            .order_by(desc(PositivityGeneratedItem.created_at))
            .first()
        )
        if cached:
            return cached, True

    # Enforce per-user daily refresh quota for live Gemini calls
    limit = max(1, int(settings.GEMINI_DAILY_REFRESH_LIMIT))
    used_today = _count_today_gemini_calls(db, user.id)
    if refresh and used_today >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"You have reached today's fresh generation limit ({limit}). Your saved thoughts and earlier reflections remain available anytime.",
        )

    recent_texts = [
        r[0]
        for r in db.query(PositivityGeneratedItem.content_text)
        .filter(
            PositivityGeneratedItem.user_id == user.id,
            PositivityGeneratedItem.content_type == content_type,
            PositivityGeneratedItem.language == language,
        )
        .order_by(desc(PositivityGeneratedItem.created_at))
        .limit(8)
        .all()
    ]

    # Never send journal text or clinical records to Gemini
    gen_fn = _GENERATORS[content_type]
    if settings.GEMINI_API_KEY and used_today >= limit:
        # Soft-cap non-refresh calls via fallback if daily limit already met
        result = _fallback_only(content_type, language, recent_texts)
    else:
        result = gen_fn(
            language=language,
            mood=mood,
            preference=preference,
            journey_stage=journey_stage,
            recent_texts=recent_texts,
        )

    row = PositivityGeneratedItem(
        user_id=user.id,
        content_type=result["content_type"],
        language=language,
        mood_context=mood,
        preference_context=preference,
        content_text=result["content_text"],
        challenge_title=result["challenge_title"],
        challenge_category=result["challenge_category"],
        source=result["source"],
        model_name=result["model_name"],
        safety_notice=result["safety_notice"],
        created_at=now,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row, False


def _fallback_only(content_type: str, language: str, recent_texts: list[str]) -> dict:
    from app.services.gemini_positivity import (
        FALLBACK_AFFIRMATIONS,
        FALLBACK_CHALLENGES,
        FALLBACK_GRATITUDE_PROMPTS,
        FALLBACK_THOUGHTS,
        _pick_fresh,
    )

    if content_type == "challenge":
        picked = _pick_fresh(FALLBACK_CHALLENGES.get(language, FALLBACK_CHALLENGES["en"]), recent_texts, key="challenge")
        return {
            "content_type": "challenge",
            "content_text": picked["challenge"],
            "challenge_title": picked["title"],
            "challenge_category": picked["category"],
            "source": "fallback",
            "model_name": None,
            "safety_notice": None,
        }
    pools = {
        "thought": FALLBACK_THOUGHTS,
        "gratitude_prompt": FALLBACK_GRATITUDE_PROMPTS,
        "affirmation": FALLBACK_AFFIRMATIONS,
    }
    pool = pools[content_type]
    return {
        "content_type": content_type,
        "content_text": _pick_fresh(pool.get(language, pool["en"]), recent_texts),
        "challenge_title": None,
        "challenge_category": None,
        "source": "fallback",
        "model_name": None,
        "safety_notice": None,
    }


def _compute_progress(db: Session, user_id: str) -> dict:
    challenge_rows = (
        db.query(PositivityChallengeCompletion.completed_date)
        .filter(PositivityChallengeCompletion.user_id == user_id)
        .all()
    )
    journal_rows = (
        db.query(GratitudeJournalEntry.session_date)
        .filter(GratitudeJournalEntry.user_id == user_id)
        .all()
    )
    mood_rows = (
        db.query(MoodLog.log_date)
        .filter(MoodLog.user_id == user_id)
        .all()
    )
    saved_count = (
        db.query(PositivitySavedThought.id)
        .filter(PositivitySavedThought.user_id == user_id)
        .count()
    )

    active_dates: set[date] = (
        {r[0] for r in challenge_rows}
        | {r[0] for r in journal_rows}
        | {r[0] for r in mood_rows}
    )
    today = date.today()
    current_streak = 0
    cursor = today if today in active_dates else (today - timedelta(days=1))
    while cursor in active_dates:
        current_streak += 1
        cursor -= timedelta(days=1)

    best_streak = 0
    run = 0
    prev: Optional[date] = None
    for d in sorted(active_dates):
        if prev is not None and d == prev + timedelta(days=1):
            run += 1
        else:
            run = 1
        best_streak = max(best_streak, run)
        prev = d

    thirty_ago = today - timedelta(days=29)
    active_days_30d = sum(1 for d in active_dates if d >= thirty_ago)

    return {
        "completed_challenges": len(challenge_rows),
        "journal_entries": len(journal_rows),
        "journal_sessions": len({r[0] for r in journal_rows}),
        "saved_thoughts": saved_count,
        "mood_check_ins": len(mood_rows),
        "active_days_last_30": active_days_30d,
        "current_streak_days": current_streak,
        "best_streak_days": best_streak,
    }


@router.get("/dashboard")
def get_dashboard(
    language: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lang = language if language in ("en", "hi", "mr") else (
        current_user.preferred_language if current_user.preferred_language in ("en", "hi", "mr") else "en"
    )
    latest_mood = (
        db.query(MoodLog)
        .filter(MoodLog.user_id == current_user.id)
        .order_by(desc(MoodLog.created_at))
        .first()
    )
    mood_ctx = latest_mood.mood if latest_mood and latest_mood.mood in _MOOD_ORDER else None

    thought, thought_cached = _get_or_generate_item(db, current_user, content_type="thought", language=lang, mood=mood_ctx)
    challenge, challenge_cached = _get_or_generate_item(db, current_user, content_type="challenge", language=lang, mood=mood_ctx)
    prompt, _ = _get_or_generate_item(db, current_user, content_type="gratitude_prompt", language=lang, mood=mood_ctx)
    affirmation, _ = _get_or_generate_item(db, current_user, content_type="affirmation", language=lang, mood=mood_ctx)

    saved_ids, completed_map = _user_flags(db, current_user.id)
    saved_preview_rows = (
        db.query(PositivityGeneratedItem)
        .join(PositivitySavedThought, PositivitySavedThought.generated_item_id == PositivityGeneratedItem.id)
        .filter(PositivitySavedThought.user_id == current_user.id)
        .order_by(desc(PositivitySavedThought.created_at))
        .limit(4)
        .all()
    )
    today_journal_count = (
        db.query(GratitudeJournalEntry.id)
        .filter(
            GratitudeJournalEntry.user_id == current_user.id,
            GratitudeJournalEntry.session_date == date.today(),
        )
        .count()
    )
    settings = get_settings()
    return {
        "language": lang,
        "greeting_name": current_user.full_name.split()[0] if current_user.full_name else "Friend",
        "gemini_configured": bool((settings.GEMINI_API_KEY or "").strip()),
        "daily_refresh_used": _count_today_gemini_calls(db, current_user.id),
        "daily_refresh_limit": max(1, int(settings.GEMINI_DAILY_REFRESH_LIMIT)),
        "disclaimer": WELLNESS_DISCLAIMER.get(lang, WELLNESS_DISCLAIMER["en"]),
        "today_thought": {**_serialize_item(thought, saved_ids, completed_map), "cached": thought_cached},
        "today_challenge": {**_serialize_item(challenge, saved_ids, completed_map), "cached": challenge_cached},
        "gratitude_prompt": _serialize_item(prompt, saved_ids, completed_map),
        "today_affirmation": _serialize_item(affirmation, saved_ids, completed_map),
        "latest_mood": (
            {
                "id": latest_mood.id,
                "mood": latest_mood.mood,
                "note": latest_mood.note,
                "log_date": latest_mood.log_date.isoformat(),
                "created_at": latest_mood.created_at.isoformat(),
            }
            if latest_mood
            else None
        ),
        "today_journal_count": today_journal_count,
        "saved_preview": [_serialize_item(r, saved_ids, completed_map) for r in saved_preview_rows],
        "progress": _compute_progress(db, current_user.id),
    }


@router.post("/generate")
def generate_content(
    payload: GeneratePositivityRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item, cached = _get_or_generate_item(
        db,
        current_user,
        content_type=payload.content_type,
        language=payload.language,
        mood=payload.mood,
        preference=payload.preference,
        journey_stage=payload.journey_stage,
        refresh=payload.refresh,
    )
    saved_ids, completed_map = _user_flags(db, current_user.id)
    settings = get_settings()
    return {
        "item": _serialize_item(item, saved_ids, completed_map),
        "cached": cached,
        "daily_refresh_used": _count_today_gemini_calls(db, current_user.id),
        "daily_refresh_limit": max(1, int(settings.GEMINI_DAILY_REFRESH_LIMIT)),
        "disclaimer": WELLNESS_DISCLAIMER.get(payload.language, WELLNESS_DISCLAIMER["en"]),
    }


@router.get("/history")
def list_history(
    content_type: Optional[str] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(PositivityGeneratedItem).filter(PositivityGeneratedItem.user_id == current_user.id)
    if content_type in _GENERATORS:
        q = q.filter(PositivityGeneratedItem.content_type == content_type)
    rows = q.order_by(desc(PositivityGeneratedItem.created_at)).limit(limit).all()
    saved_ids, completed_map = _user_flags(db, current_user.id)
    return [_serialize_item(r, saved_ids, completed_map) for r in rows]


@router.get("/favorites")
def list_favorites(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(PositivityGeneratedItem)
        .join(PositivitySavedThought, PositivitySavedThought.generated_item_id == PositivityGeneratedItem.id)
        .filter(PositivitySavedThought.user_id == current_user.id)
        .order_by(desc(PositivitySavedThought.created_at))
        .all()
    )
    saved_ids, completed_map = _user_flags(db, current_user.id)
    return [_serialize_item(r, saved_ids, completed_map) for r in rows]


@router.post("/thoughts/{item_id}/favorite")
def toggle_favorite_thought(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.get(PositivityGeneratedItem, item_id)
    if not item or item.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Reflection not found.")
    existing = (
        db.query(PositivitySavedThought)
        .filter(
            PositivitySavedThought.user_id == current_user.id,
            PositivitySavedThought.generated_item_id == item_id,
        )
        .first()
    )
    if existing:
        db.delete(existing)
        db.commit()
        return {"id": item_id, "is_favorite": False}
    db.add(PositivitySavedThought(user_id=current_user.id, generated_item_id=item_id))
    db.commit()
    return {"id": item_id, "is_favorite": True}


@router.delete("/favorites/{item_id}")
def delete_favorite_thought(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(PositivitySavedThought)
        .filter(
            PositivitySavedThought.user_id == current_user.id,
            PositivitySavedThought.generated_item_id == item_id,
        )
        .first()
    )
    if existing:
        db.delete(existing)
        db.commit()
    return {"id": item_id, "is_favorite": False}


@router.post("/challenges/{item_id}/complete")
def complete_challenge(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.get(PositivityGeneratedItem, item_id)
    if not item or item.user_id != current_user.id or item.content_type != "challenge":
        raise HTTPException(status_code=404, detail="Challenge not found.")
    existing = (
        db.query(PositivityChallengeCompletion)
        .filter(
            PositivityChallengeCompletion.user_id == current_user.id,
            PositivityChallengeCompletion.generated_item_id == item_id,
        )
        .first()
    )
    if existing:
        return {
            "id": item_id,
            "is_completed": True,
            "already_completed": True,
            "completed_at": existing.completed_at.isoformat(),
        }
    now = _utcnow()
    row = PositivityChallengeCompletion(
        user_id=current_user.id,
        generated_item_id=item_id,
        completed_date=date.today(),
        completed_at=now,
    )
    try:
        db.add(row)
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = (
            db.query(PositivityChallengeCompletion)
            .filter(
                PositivityChallengeCompletion.user_id == current_user.id,
                PositivityChallengeCompletion.generated_item_id == item_id,
            )
            .first()
        )
        return {
            "id": item_id,
            "is_completed": True,
            "already_completed": True,
            "completed_at": existing.completed_at.isoformat() if existing else now.isoformat(),
        }
    return {
        "id": item_id,
        "is_completed": True,
        "already_completed": False,
        "completed_at": now.isoformat(),
    }


@router.get("/challenges/completed")
def list_completed_challenges(
    limit: int = Query(default=40, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(PositivityGeneratedItem, PositivityChallengeCompletion)
        .join(
            PositivityChallengeCompletion,
            PositivityChallengeCompletion.generated_item_id == PositivityGeneratedItem.id,
        )
        .filter(PositivityChallengeCompletion.user_id == current_user.id)
        .order_by(desc(PositivityChallengeCompletion.completed_at))
        .limit(limit)
        .all()
    )
    saved_ids, completed_map = _user_flags(db, current_user.id)
    return [_serialize_item(item, saved_ids, completed_map) for item, _comp in rows]


@router.get("/journal")
def list_journal_sessions(
    session_date: Optional[date] = Query(default=None),
    limit: int = Query(default=30, ge=1, le=90),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(GratitudeJournalEntry).filter(GratitudeJournalEntry.user_id == current_user.id)
    if session_date:
        q = q.filter(GratitudeJournalEntry.session_date == session_date)
    rows = (
        q.order_by(desc(GratitudeJournalEntry.session_date), GratitudeJournalEntry.slot_number.asc())
        .limit(limit * 3)
        .all()
    )
    grouped: dict[str, list[dict]] = {}
    for r in rows:
        key = r.session_date.isoformat()
        grouped.setdefault(key, []).append(
            {
                "id": r.id,
                "session_date": key,
                "slot_number": r.slot_number,
                "prompt_text": r.prompt_text,
                "entry_text": r.entry_text,
                "created_at": r.created_at.isoformat(),
                "updated_at": r.updated_at.isoformat(),
            }
        )
    return [{"session_date": k, "entries": v} for k, v in list(grouped.items())[:limit]]


@router.post("/journal", status_code=status.HTTP_201_CREATED)
def create_journal_entries(
    payload: GratitudeJournalCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    target_date = payload.session_date or date.today()
    cleaned = [e.strip() for e in payload.entries if e and e.strip()]
    if not cleaned:
        raise HTTPException(status_code=422, detail="Please enter at least one gratitude reflection.")
    if len(cleaned) > 3:
        raise HTTPException(status_code=422, detail="Up to 3 gratitude entries are supported per session.")

    existing_slots = {
        r.slot_number
        for r in db.query(GratitudeJournalEntry.slot_number)
        .filter(
            GratitudeJournalEntry.user_id == current_user.id,
            GratitudeJournalEntry.session_date == target_date,
        )
        .all()
    }
    available_slots = [s for s in (1, 2, 3) if s not in existing_slots]
    if len(cleaned) > len(available_slots):
        raise HTTPException(
            status_code=409,
            detail=f"You already have {len(existing_slots)} gratitude entries for {target_date.isoformat()} (maximum 3 per session). Edit or delete an existing entry first.",
        )

    now = _utcnow()
    created = []
    for text_val, slot in zip(cleaned, available_slots):
        if len(text_val) > 800:
            raise HTTPException(status_code=422, detail="Each gratitude entry must be 800 characters or fewer.")
        row = GratitudeJournalEntry(
            user_id=current_user.id,
            session_date=target_date,
            slot_number=slot,
            prompt_text=(payload.prompt_text or "").strip()[:280] or None,
            entry_text=text_val,
            created_at=now,
            updated_at=now,
        )
        db.add(row)
        created.append(row)
    db.commit()
    for row in created:
        db.refresh(row)

    # Never log journal entry text!
    return {
        "session_date": target_date.isoformat(),
        "entries": [
            {
                "id": r.id,
                "session_date": r.session_date.isoformat(),
                "slot_number": r.slot_number,
                "prompt_text": r.prompt_text,
                "entry_text": r.entry_text,
                "created_at": r.created_at.isoformat(),
                "updated_at": r.updated_at.isoformat(),
            }
            for r in created
        ],
    }


@router.put("/journal/{entry_id}")
def update_journal_entry(
    entry_id: str,
    payload: GratitudeJournalUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(GratitudeJournalEntry, entry_id)
    if not row or row.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Journal entry not found.")
    cleaned = payload.entry_text.strip()
    if not cleaned:
        raise HTTPException(status_code=422, detail="Journal entry cannot be empty.")
    row.entry_text = cleaned
    row.updated_at = _utcnow()
    db.commit()
    db.refresh(row)
    return {
        "id": row.id,
        "session_date": row.session_date.isoformat(),
        "slot_number": row.slot_number,
        "prompt_text": row.prompt_text,
        "entry_text": row.entry_text,
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
    }


@router.delete("/journal/{entry_id}")
def delete_journal_entry(
    entry_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(GratitudeJournalEntry, entry_id)
    if not row or row.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Journal entry not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": entry_id}


@router.get("/moods")
def list_reflection_moods(
    days: int = Query(default=30, ge=7, le=90),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cutoff = date.today() - timedelta(days=days - 1)
    rows = (
        db.query(MoodLog)
        .filter(MoodLog.user_id == current_user.id, MoodLog.log_date >= cutoff)
        .order_by(desc(MoodLog.created_at))
        .all()
    )
    distribution: dict[str, int] = {m: 0 for m in _MOOD_ORDER}
    daily_map: dict[str, dict[str, int]] = {}
    for r in rows:
        if r.mood in distribution:
            distribution[r.mood] += 1
        else:
            distribution[r.mood] = distribution.get(r.mood, 0) + 1
        dk = r.log_date.isoformat()
        daily_map.setdefault(dk, {})[r.mood] = daily_map.get(dk, {}).get(r.mood, 0) + 1

    return {
        "days": days,
        "total": len(rows),
        "distribution": [{"mood": k, "count": v} for k, v in distribution.items()],
        "entries": [
            {
                "id": r.id,
                "mood": r.mood,
                "note": r.note,
                "log_date": r.log_date.isoformat(),
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
        "disclaimer": WELLNESS_DISCLAIMER.get(
            current_user.preferred_language if current_user.preferred_language in ("en", "hi", "mr") else "en",
            WELLNESS_DISCLAIMER["en"],
        ),
    }


@router.post("/moods", status_code=status.HTTP_201_CREATED)
def log_reflection_mood(
    payload: ReflectionMoodCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lang = current_user.preferred_language if current_user.preferred_language in ("en", "hi", "mr") else "en"
    note_clean = (payload.note or "").strip()[:300] or None
    safety_notice = DISCOMFORT_NOTICES[lang] if detect_dental_concern(note_clean) else None

    row = MoodLog(
        user_id=current_user.id,
        mood=payload.mood,
        note=note_clean,
        log_date=payload.log_date or date.today(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    # Never send mood note to Gemini or log it!
    return {
        "id": row.id,
        "mood": row.mood,
        "note": row.note,
        "log_date": row.log_date.isoformat(),
        "created_at": row.created_at.isoformat(),
        "safety_notice": safety_notice,
    }


@router.get("/progress")
def get_progress(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _compute_progress(db, current_user.id)
