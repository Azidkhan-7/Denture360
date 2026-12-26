from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    EducationalVideo,
    User,
    UserSavedVideo,
    UserVideoCompletion,
    VideoCategory,
    VideoWatchHistory,
)
from app.schemas.videos import AdminVideoCreate, AdminVideoUpdate
from app.services.audit import record_audit_log
from app.services.permissions import client_ip, get_current_user, require_roles
from app.services.youtube import (
    YouTubeServiceError,
    fetch_video_metadata,
    get_quota_cache_stats,
    search_youtube_videos,
    validate_youtube_video_id,
)

router = APIRouter(tags=["Video Learning Hub"])

DEFAULT_DISCLAIMER = (
    "Videos are for general educational purposes and do not replace professional dental consultation."
)

DEFAULT_CATEGORIES = [
    (
        "denture-cleaning-hygiene",
        "Denture Cleaning & Hygiene",
        "Gentle daily brushing, soaking, and safe cleanser techniques for complete and partial dentures.",
        "sparkles",
        1,
    ),
    (
        "wear-remove-dentures",
        "How to Wear & Remove Dentures",
        "Step-by-step guidance for inserting, seating, and removing dentures safely without bending clasps.",
        "hand",
        2,
    ),
    (
        "eating-speaking-dentures",
        "Eating & Speaking with Dentures",
        "Practical tips for comfortable chewing, balanced biting, and clear speech during adaptation.",
        "utensils",
        3,
    ),
    (
        "denture-maintenance",
        "Denture Maintenance",
        "Overnight storage, routine dental check-ups, relining signs, and protecting acrylic and metal frames.",
        "wrench",
        4,
    ),
    (
        "common-denture-problems",
        "Common Denture Problems",
        "Understanding soreness, looseness, clicking, irritation spots, and when to see your dentist.",
        "alert-circle",
        5,
    ),
    (
        "types-of-dentures",
        "Understanding Different Types of Dentures",
        "Compare complete dentures, cobalt-chromium RPDs, acrylic partials, and implant-supported options.",
        "layers",
        6,
    ),
    (
        "oral-health-gum-care",
        "Oral Health & Gum Care",
        "Caring for gums, tongue, palate, and remaining natural anchor teeth for long-term comfort.",
        "heart-pulse",
        7,
    ),
    (
        "tips-new-patients",
        "Tips for New Denture Patients",
        "Calm encouragement, early adjustment expectations, and routines for first-time denture wearers.",
        "compass",
        8,
    ),
]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_categories_if_empty(db: Session) -> None:
    """Race-safe safety net for local zero-setup SQLite runs created via create_all()."""
    if db.query(VideoCategory.id).first():
        return
    try:
        existing_slugs = {r[0] for r in db.query(VideoCategory.slug).all()}
        for slug, name, desc, icon_key, sort_order in DEFAULT_CATEGORIES:
            if slug not in existing_slugs:
                db.add(
                    VideoCategory(
                        slug=slug,
                        name=name,
                        description=desc,
                        icon_key=icon_key,
                        sort_order=sort_order,
                        is_active=True,
                    )
                )
        db.commit()
    except IntegrityError:
        db.rollback()


def _parse_iso_dt(val: str | None) -> datetime | None:
    if not val:
        return None
    try:
        return datetime.fromisoformat(val.replace("Z", "+00:00"))
    except ValueError:
        return None


def _serialize_video(
    v: EducationalVideo,
    category: VideoCategory | None,
    saved_ids: set[str],
    completed_ids: set[str],
    watch_map: dict[str, VideoWatchHistory] | None = None,
) -> dict:
    w = watch_map.get(v.id) if watch_map else None
    return {
        "id": v.id,
        "youtube_video_id": v.youtube_video_id,
        "category_id": v.category_id,
        "category_slug": category.slug if category else "",
        "category_name": category.name if category else "",
        "title": v.title,
        "description": v.description,
        "thumbnail_url": v.thumbnail_url,
        "channel_name": v.channel_name,
        "channel_id": v.channel_id,
        "duration_seconds": v.duration_seconds,
        "duration_label": v.duration_label,
        "published_at_youtube": v.published_at_youtube.isoformat() if v.published_at_youtube else None,
        "is_embeddable": v.is_embeddable,
        "availability_status": v.availability_status,
        "source_credibility_note": v.source_credibility_note,
        "disclaimer": v.disclaimer,
        "is_featured": v.is_featured,
        "is_published": v.is_published,
        "approved_at": v.approved_at.isoformat() if v.approved_at else None,
        "metadata_refreshed_at": v.metadata_refreshed_at.isoformat() if v.metadata_refreshed_at else None,
        "created_at": v.created_at.isoformat(),
        "updated_at": v.updated_at.isoformat(),
        "is_saved": v.id in saved_ids,
        "is_completed": v.id in completed_ids,
        "last_watched_at": w.last_watched_at.isoformat() if w else None,
        "watch_count": w.watch_count if w else 0,
    }


def _user_progress_sets(db: Session, user_id: str) -> tuple[set[str], set[str], dict[str, VideoWatchHistory]]:
    saved_ids = {
        r.video_id for r in db.query(UserSavedVideo).filter(UserSavedVideo.user_id == user_id).all()
    }
    completed_ids = {
        r.video_id for r in db.query(UserVideoCompletion).filter(UserVideoCompletion.user_id == user_id).all()
    }
    watch_map = {
        r.video_id: r for r in db.query(VideoWatchHistory).filter(VideoWatchHistory.user_id == user_id).all()
    }
    return saved_ids, completed_ids, watch_map


def _categories_by_id(db: Session) -> dict[str, VideoCategory]:
    return {c.id: c for c in db.query(VideoCategory).all()}


# ---------------------------------------------------------------------------
# Authenticated Read Endpoints (Patients, Doctors, Caregivers, Admin)
# ---------------------------------------------------------------------------


@router.get("/videos/categories")
def list_video_categories(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _ensure_categories_if_empty(db)
    categories = (
        db.query(VideoCategory)
        .filter(VideoCategory.is_active.is_(True))
        .order_by(VideoCategory.sort_order.asc(), VideoCategory.name.asc())
        .all()
    )
    published_rows = (
        db.query(EducationalVideo.category_id)
        .filter(EducationalVideo.is_published.is_(True))
        .all()
    )
    counts: dict[str, int] = {}
    for (cat_id,) in published_rows:
        counts[cat_id] = counts.get(cat_id, 0) + 1

    return [
        {
            "id": c.id,
            "slug": c.slug,
            "name": c.name,
            "description": c.description,
            "icon_key": c.icon_key,
            "sort_order": c.sort_order,
            "video_count": counts.get(c.id, 0),
        }
        for c in categories
    ]


@router.get("/videos/featured")
def list_featured_videos(
    limit: int = Query(default=6, ge=1, le=20),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cats = _categories_by_id(db)
    saved_ids, completed_ids, watch_map = _user_progress_sets(db, current_user.id)
    rows = (
        db.query(EducationalVideo)
        .filter(EducationalVideo.is_published.is_(True), EducationalVideo.is_featured.is_(True))
        .order_by(EducationalVideo.approved_at.desc(), EducationalVideo.created_at.desc())
        .limit(limit)
        .all()
    )
    return [_serialize_video(v, cats.get(v.category_id), saved_ids, completed_ids, watch_map) for v in rows]


@router.get("/videos")
def list_published_videos(
    category: Optional[str] = Query(default=None, description="Category slug or ID"),
    q: Optional[str] = Query(default=None, max_length=120),
    featured: Optional[bool] = Query(default=None),
    sort: str = Query(default="recent"),
    limit: int = Query(default=24, ge=1, le=60),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _ensure_categories_if_empty(db)
    cats = _categories_by_id(db)
    query = db.query(EducationalVideo).filter(EducationalVideo.is_published.is_(True))

    if category:
        matched_cat = next(
            (c for c in cats.values() if c.slug == category or c.id == category),
            None,
        )
        if not matched_cat:
            return {"total": 0, "limit": limit, "offset": offset, "items": []}
        query = query.filter(EducationalVideo.category_id == matched_cat.id)

    if featured is not None:
        query = query.filter(EducationalVideo.is_featured.is_(featured))

    if q and q.strip():
        pat = f"%{q.strip()}%"
        query = query.filter(
            or_(
                EducationalVideo.title.ilike(pat),
                EducationalVideo.description.ilike(pat),
                EducationalVideo.channel_name.ilike(pat),
            )
        )

    total = query.count()
    if sort == "title":
        query = query.order_by(EducationalVideo.title.asc())
    else:
        query = query.order_by(EducationalVideo.approved_at.desc(), EducationalVideo.created_at.desc())

    rows = query.offset(offset).limit(limit).all()
    saved_ids, completed_ids, watch_map = _user_progress_sets(db, current_user.id)
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": [_serialize_video(v, cats.get(v.category_id), saved_ids, completed_ids, watch_map) for v in rows],
    }


@router.get("/videos/my-learning")
def get_my_learning(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns strictly the signed-in user's Watch Later, Recently Watched, and Completed videos."""
    cats = _categories_by_id(db)
    saved_rows = (
        db.query(UserSavedVideo)
        .filter(UserSavedVideo.user_id == current_user.id)
        .order_by(UserSavedVideo.created_at.desc())
        .all()
    )
    history_rows = (
        db.query(VideoWatchHistory)
        .filter(VideoWatchHistory.user_id == current_user.id)
        .order_by(VideoWatchHistory.last_watched_at.desc())
        .limit(30)
        .all()
    )
    completed_rows = (
        db.query(UserVideoCompletion)
        .filter(UserVideoCompletion.user_id == current_user.id)
        .order_by(UserVideoCompletion.completed_at.desc())
        .all()
    )

    all_ids = {r.video_id for r in saved_rows} | {r.video_id for r in history_rows} | {r.video_id for r in completed_rows}
    if not all_ids:
        return {"watch_later": [], "recently_watched": [], "completed": []}

    videos_by_id = {
        v.id: v
        for v in db.query(EducationalVideo)
        .filter(EducationalVideo.id.in_(all_ids), EducationalVideo.is_published.is_(True))
        .all()
    }
    saved_ids = {r.video_id for r in saved_rows}
    completed_ids = {r.video_id for r in completed_rows}
    watch_map = {r.video_id: r for r in history_rows}

    return {
        "watch_later": [
            _serialize_video(videos_by_id[r.video_id], cats.get(videos_by_id[r.video_id].category_id), saved_ids, completed_ids, watch_map)
            for r in saved_rows
            if r.video_id in videos_by_id
        ],
        "recently_watched": [
            _serialize_video(videos_by_id[r.video_id], cats.get(videos_by_id[r.video_id].category_id), saved_ids, completed_ids, watch_map)
            for r in history_rows
            if r.video_id in videos_by_id
        ],
        "completed": [
            {
                **_serialize_video(videos_by_id[r.video_id], cats.get(videos_by_id[r.video_id].category_id), saved_ids, completed_ids, watch_map),
                "completed_at": r.completed_at.isoformat(),
            }
            for r in completed_rows
            if r.video_id in videos_by_id
        ],
    }


@router.get("/videos/{video_id}")
def get_video_detail(
    video_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video = db.get(EducationalVideo, video_id)
    if not video or (not video.is_published and current_user.role != "admin"):
        raise HTTPException(status_code=404, detail="Video not found.")
    cats = _categories_by_id(db)
    saved_ids, completed_ids, watch_map = _user_progress_sets(db, current_user.id)

    related = (
        db.query(EducationalVideo)
        .filter(
            EducationalVideo.is_published.is_(True),
            EducationalVideo.category_id == video.category_id,
            EducationalVideo.id != video.id,
        )
        .order_by(EducationalVideo.is_featured.desc(), EducationalVideo.approved_at.desc())
        .limit(6)
        .all()
    )
    return {
        "video": _serialize_video(video, cats.get(video.category_id), saved_ids, completed_ids, watch_map),
        "related": [_serialize_video(rv, cats.get(rv.category_id), saved_ids, completed_ids, watch_map) for rv in related],
    }


@router.post("/videos/{video_id}/watch")
def record_video_watch(
    video_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video = db.get(EducationalVideo, video_id)
    if not video or (not video.is_published and current_user.role != "admin"):
        raise HTTPException(status_code=404, detail="Video not found.")
    now = _utcnow()
    entry = (
        db.query(VideoWatchHistory)
        .filter(VideoWatchHistory.user_id == current_user.id, VideoWatchHistory.video_id == video_id)
        .first()
    )
    if entry:
        entry.watch_count += 1
        entry.last_watched_at = now
    else:
        entry = VideoWatchHistory(
            user_id=current_user.id,
            video_id=video_id,
            watch_count=1,
            last_watched_at=now,
            created_at=now,
        )
        db.add(entry)
    db.commit()
    return {"video_id": video_id, "watch_count": entry.watch_count, "last_watched_at": now.isoformat()}


@router.post("/videos/{video_id}/save")
def save_video_watch_later(
    video_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video = db.get(EducationalVideo, video_id)
    if not video or not video.is_published:
        raise HTTPException(status_code=404, detail="Video not found.")
    existing = (
        db.query(UserSavedVideo)
        .filter(UserSavedVideo.user_id == current_user.id, UserSavedVideo.video_id == video_id)
        .first()
    )
    if not existing:
        db.add(UserSavedVideo(user_id=current_user.id, video_id=video_id))
        db.commit()
    return {"video_id": video_id, "is_saved": True}


@router.delete("/videos/{video_id}/save")
def remove_video_watch_later(
    video_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(UserSavedVideo)
        .filter(UserSavedVideo.user_id == current_user.id, UserSavedVideo.video_id == video_id)
        .first()
    )
    if existing:
        db.delete(existing)
        db.commit()
    return {"video_id": video_id, "is_saved": False}


@router.post("/videos/{video_id}/complete")
def mark_video_completed(
    video_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    video = db.get(EducationalVideo, video_id)
    if not video or not video.is_published:
        raise HTTPException(status_code=404, detail="Video not found.")
    existing = (
        db.query(UserVideoCompletion)
        .filter(UserVideoCompletion.user_id == current_user.id, UserVideoCompletion.video_id == video_id)
        .first()
    )
    if not existing:
        existing = UserVideoCompletion(user_id=current_user.id, video_id=video_id, completed_at=_utcnow())
        db.add(existing)
        db.commit()
    return {"video_id": video_id, "is_completed": True, "completed_at": existing.completed_at.isoformat()}


@router.delete("/videos/{video_id}/complete")
def unmark_video_completed(
    video_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(UserVideoCompletion)
        .filter(UserVideoCompletion.user_id == current_user.id, UserVideoCompletion.video_id == video_id)
        .first()
    )
    if existing:
        db.delete(existing)
        db.commit()
    return {"video_id": video_id, "is_completed": False}


# ---------------------------------------------------------------------------
# Admin-Only YouTube Discovery & Library Curation Endpoints
# ---------------------------------------------------------------------------


@router.get("/admin/videos/status")
def admin_video_status(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    _ensure_categories_if_empty(db)
    stats = get_quota_cache_stats(db)
    return {
        **stats,
        "total_videos": db.query(EducationalVideo).count(),
        "published_videos": db.query(EducationalVideo).filter(EducationalVideo.is_published.is_(True)).count(),
        "featured_videos": db.query(EducationalVideo).filter(EducationalVideo.is_featured.is_(True)).count(),
    }


@router.get("/admin/videos/youtube-search")
def admin_youtube_search(
    request: Request,
    q: str = Query(min_length=2, max_length=160),
    max_results: int = Query(default=8, ge=1, le=15),
    refresh: bool = Query(default=False),
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    try:
        result = search_youtube_videos(db, q, max_results=max_results, refresh=refresh)
    except YouTubeServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    existing_ids = {
        r[0]
        for r in db.query(EducationalVideo.youtube_video_id).all()
    }
    for item in result["items"]:
        item["already_in_library"] = item["youtube_video_id"] in existing_ids

    record_audit_log(
        db,
        action="admin.youtube_search",
        entity_type="youtube_search",
        actor_user_id=admin_user.id,
        details={"query": q.strip(), "cached": result["cached"], "count": len(result["items"])},
        ip_address=client_ip(request),
    )
    db.commit()
    return result


@router.get("/admin/videos/youtube-preview/{youtube_video_id}")
def admin_youtube_preview(
    youtube_video_id: str,
    _admin: User = Depends(require_roles("admin")),
):
    try:
        return fetch_video_metadata(youtube_video_id)
    except YouTubeServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@router.get("/admin/videos")
def admin_list_videos(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    _ensure_categories_if_empty(db)
    cats = _categories_by_id(db)
    rows = db.query(EducationalVideo).order_by(EducationalVideo.updated_at.desc()).all()
    return [_serialize_video(v, cats.get(v.category_id), set(), set()) for v in rows]


@router.post("/admin/videos", status_code=status.HTTP_201_CREATED)
def admin_add_video(
    payload: AdminVideoCreate,
    request: Request,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    _ensure_categories_if_empty(db)
    try:
        yt_id = validate_youtube_video_id(payload.youtube_video_id)
    except YouTubeServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    if db.query(EducationalVideo).filter(EducationalVideo.youtube_video_id == yt_id).first():
        raise HTTPException(status_code=409, detail="This YouTube video is already in the library.")

    category = db.get(VideoCategory, payload.category_id)
    if not category:
        raise HTTPException(status_code=404, detail="Selected video category not found.")

    try:
        meta = fetch_video_metadata(yt_id)
    except YouTubeServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)

    now = _utcnow()
    video = EducationalVideo(
        youtube_video_id=yt_id,
        category_id=category.id,
        title=(payload.title or meta["title"]).strip()[:220],
        description=payload.description if payload.description is not None else meta["description"],
        thumbnail_url=meta["thumbnail_url"],
        channel_name=meta["channel_name"],
        channel_id=meta["channel_id"],
        duration_seconds=meta["duration_seconds"],
        duration_label=meta["duration_label"],
        published_at_youtube=_parse_iso_dt(meta["published_at_youtube"]),
        is_embeddable=meta["is_embeddable"],
        availability_status=meta["availability_status"],
        source_credibility_note=payload.source_credibility_note.strip() if payload.source_credibility_note else None,
        disclaimer=payload.disclaimer.strip() if payload.disclaimer else DEFAULT_DISCLAIMER,
        is_featured=payload.is_featured,
        is_published=payload.is_published,
        approved_by_user_id=admin_user.id if payload.is_published else None,
        approved_at=now if payload.is_published else None,
        metadata_refreshed_at=now,
        created_by_user_id=admin_user.id,
    )
    db.add(video)
    db.flush()

    record_audit_log(
        db,
        action="admin.video_create",
        entity_type="educational_video",
        actor_user_id=admin_user.id,
        entity_id=video.id,
        details={"youtube_video_id": yt_id, "category": category.slug, "is_published": video.is_published},
        ip_address=client_ip(request),
    )
    db.commit()
    db.refresh(video)
    return _serialize_video(video, category, set(), set())


@router.put("/admin/videos/{video_id}")
def admin_update_video(
    video_id: str,
    payload: AdminVideoUpdate,
    request: Request,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    video = db.get(EducationalVideo, video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found.")

    if payload.category_id is not None:
        cat = db.get(VideoCategory, payload.category_id)
        if not cat:
            raise HTTPException(status_code=404, detail="Selected video category not found.")
        video.category_id = cat.id

    if payload.title is not None:
        video.title = payload.title.strip()
    if payload.description is not None:
        video.description = payload.description
    if payload.source_credibility_note is not None:
        video.source_credibility_note = payload.source_credibility_note.strip() or None
    if payload.disclaimer is not None:
        video.disclaimer = payload.disclaimer.strip() or DEFAULT_DISCLAIMER
    if payload.is_featured is not None:
        video.is_featured = payload.is_featured
    if payload.is_published is not None:
        was_published = video.is_published
        video.is_published = payload.is_published
        if payload.is_published and not was_published:
            video.approved_by_user_id = admin_user.id
            video.approved_at = _utcnow()

    if payload.refresh_metadata:
        try:
            meta = fetch_video_metadata(video.youtube_video_id)
        except YouTubeServiceError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message)
        video.thumbnail_url = meta["thumbnail_url"]
        video.channel_name = meta["channel_name"]
        video.channel_id = meta["channel_id"]
        video.duration_seconds = meta["duration_seconds"]
        video.duration_label = meta["duration_label"]
        video.is_embeddable = meta["is_embeddable"]
        video.availability_status = meta["availability_status"]
        video.published_at_youtube = _parse_iso_dt(meta["published_at_youtube"])
        video.metadata_refreshed_at = _utcnow()

    record_audit_log(
        db,
        action="admin.video_update",
        entity_type="educational_video",
        actor_user_id=admin_user.id,
        entity_id=video.id,
        details={"is_published": video.is_published, "is_featured": video.is_featured, "refreshed": payload.refresh_metadata},
        ip_address=client_ip(request),
    )
    db.commit()
    db.refresh(video)
    return _serialize_video(video, db.get(VideoCategory, video.category_id), set(), set())


@router.delete("/admin/videos/{video_id}")
def admin_delete_video(
    video_id: str,
    request: Request,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    video = db.get(EducationalVideo, video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found.")
    yt_id = video.youtube_video_id
    db.delete(video)
    record_audit_log(
        db,
        action="admin.video_delete",
        entity_type="educational_video",
        actor_user_id=admin_user.id,
        entity_id=video_id,
        details={"youtube_video_id": yt_id},
        ip_address=client_ip(request),
    )
    db.commit()
    return {"deleted": True, "id": video_id}
