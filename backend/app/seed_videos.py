"""Safe, one-time, idempotent seeder for Denture360 Video Learning Hub.

Reads curated, pre-verified metadata from `backend/app/data/curated_videos.json`
(no YouTube API key required, never touches auth, users, educational_content, or
existing video_categories rows).

Usage (dry-run first, always):
    python -m app.seed_videos --dry-run
    python -m app.seed_videos
    python -m app.seed_videos --database-url sqlite:///./tmp_test.db
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.database import _normalize_database_url
from app.models import EducationalVideo, VideoCategory

DEFAULT_MANIFEST = Path(__file__).resolve().parent / "data" / "curated_videos.json"
DEFAULT_DISCLAIMER = (
    "Videos are for general educational purposes and do not replace professional dental consultation."
)
VALID_AVAILABILITY = {"available", "unavailable", "restricted"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _parse_iso_dt(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def _build_session(database_url: str | None) -> tuple[Session, Any]:
    if not database_url:
        from app.database import SessionLocal, engine

        return SessionLocal(), engine

    norm_url = _normalize_database_url(database_url)
    is_sqlite = norm_url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    eng = create_engine(
        norm_url,
        connect_args=connect_args,
        pool_pre_ping=not is_sqlite,
        future=True,
    )
    if is_sqlite:
        @event.listens_for(eng, "connect")
        def _enable_sqlite_fks(dbapi_conn, _conn_record):
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()
    local = sessionmaker(bind=eng, autocommit=False, autoflush=False, class_=Session)
    return local(), eng


def seed_curated_videos(
    db: Session,
    manifest_path: Path = DEFAULT_MANIFEST,
    *,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Idempotently seed approved curated videos into `educational_videos`.

    - Uses existing `video_categories` rows (does NOT create or alter categories).
    - Deduplicates strictly by `youtube_video_id`.
    - Leaves `approved_by_user_id` and `created_by_user_id` NULL (no fake admin account).
    - Publishes approved entries (`approved_at=now`) while keeping flagged manual-review
      entries unpublished drafts (`is_published=False`, `is_featured=False`, `approved_at=None`).
    """
    if not manifest_path.exists():
        raise FileNotFoundError(f"Manifest not found: {manifest_path}")

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    videos = data.get("videos", [])
    if not isinstance(videos, list):
        raise ValueError("Manifest 'videos' field must be a list.")

    # Load existing categories (read-only)
    categories_by_slug = {
        c.slug: c for c in db.query(VideoCategory).all()
    }
    missing_slugs = sorted(
        {
            str(v.get("category_slug", "")).strip()
            for v in videos
            if str(v.get("category_slug", "")).strip() not in categories_by_slug
        }
    )
    if missing_slugs:
        raise RuntimeError(
            f"Missing video_categories slugs (run migration 0002 first): {missing_slugs}"
        )

    existing_yt_ids = {
        row[0] for row in db.query(EducationalVideo.youtube_video_id).all()
    }

    now = _utcnow()
    inserted = 0
    skipped = 0
    published_inserted = 0
    draft_inserted = 0
    featured_inserted = 0
    inserted_by_category: dict[str, int] = {}

    seen_in_manifest: set[str] = set()
    for entry in videos:
        yt_id = str(entry.get("youtube_video_id", "")).strip()
        if not yt_id or len(yt_id) > 20:
            raise ValueError(f"Invalid youtube_video_id in manifest: {yt_id!r}")
        if yt_id in seen_in_manifest:
            raise ValueError(f"Duplicate youtube_video_id inside manifest: {yt_id!r}")
        seen_in_manifest.add(yt_id)

        if yt_id in existing_yt_ids:
            skipped += 1
            continue

        cat_slug = str(entry["category_slug"]).strip()
        category = categories_by_slug[cat_slug]

        needs_review = bool(entry.get("needs_manual_review", False))
        is_published = bool(entry.get("is_published", False)) and not needs_review
        is_featured = bool(entry.get("is_featured", False)) and is_published

        availability = str(entry.get("availability_status") or "available").strip().lower()
        if availability not in VALID_AVAILABILITY:
            raise ValueError(f"Invalid availability_status for {yt_id}: {availability!r}")

        title = str(entry.get("title") or "").strip()[:220]
        thumbnail_url = str(entry.get("thumbnail_url") or "").strip()[:500]
        channel_name = str(entry.get("channel_name") or "").strip()[:180]
        if not title or not thumbnail_url or not channel_name:
            raise ValueError(f"Missing required metadata fields for {yt_id}")

        cred_note = str(entry.get("credibility") or "").strip()
        if needs_review and entry.get("manual_review_note"):
            cred_note = f"{cred_note} | REVIEW: {entry['manual_review_note']}"
        cred_note = cred_note[:240] or None

        disclaimer = str(entry.get("disclaimer") or DEFAULT_DISCLAIMER).strip()[:360]
        description = str(entry.get("description") or "").strip()
        duration_seconds = max(0, int(entry.get("duration_seconds") or 0))
        duration_label = str(entry.get("duration_label") or "0:00").strip()[:20]

        record = EducationalVideo(
            youtube_video_id=yt_id,
            category_id=category.id,
            title=title,
            description=description,
            thumbnail_url=thumbnail_url,
            channel_name=channel_name,
            channel_id=None,
            duration_seconds=duration_seconds,
            duration_label=duration_label,
            published_at_youtube=_parse_iso_dt(entry.get("published_at_youtube")),
            is_embeddable=bool(entry.get("is_embeddable", True)),
            availability_status=availability,
            source_credibility_note=cred_note,
            disclaimer=disclaimer,
            is_featured=is_featured,
            is_published=is_published,
            approved_by_user_id=None,
            approved_at=now if is_published else None,
            metadata_refreshed_at=now,
            created_by_user_id=None,
            created_at=now,
            updated_at=now,
        )
        if not dry_run:
            db.add(record)

        existing_yt_ids.add(yt_id)
        inserted += 1
        if is_published:
            published_inserted += 1
        else:
            draft_inserted += 1
        if is_featured:
            featured_inserted += 1
        inserted_by_category[cat_slug] = inserted_by_category.get(cat_slug, 0) + 1

    if not dry_run and inserted > 0:
        db.commit()

    return {
        "dry_run": dry_run,
        "manifest_path": str(manifest_path),
        "manifest_count": len(videos),
        "inserted": inserted,
        "skipped_duplicates": skipped,
        "published_inserted": published_inserted,
        "draft_pending_review_inserted": draft_inserted,
        "featured_inserted": featured_inserted,
        "inserted_by_category": inserted_by_category,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed curated Denture360 Video Learning Hub videos.")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help="Path to curated JSON manifest.")
    parser.add_argument("--database-url", type=str, default=None, help="Optional database URL override.")
    parser.add_argument("--dry-run", action="store_true", help="Validate and report without committing changes.")
    args = parser.parse_args()

    db, eng = _build_session(args.database_url)
    try:
        summary = seed_curated_videos(db, manifest_path=args.manifest, dry_run=args.dry_run)
        print(json.dumps(summary, indent=2))
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
        if args.database_url:
            eng.dispose()


if __name__ == "__main__":
    main()
