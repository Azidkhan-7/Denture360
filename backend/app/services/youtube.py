"""Backend-only YouTube Data API v3 integration with caching & quota protection.

Reads YOUTUBE_API_KEY strictly from backend environment settings and never
returns or logs the key value. Uses httpx (already in requirements.txt).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
import re
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import YouTubeSearchCache

YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"
YOUTUBE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
ISO_DURATION_RE = re.compile(
    r"^P(?:(?P<days>\d+)D)?(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)?$"
)
REQUEST_TIMEOUT_SECONDS = 8.0


class YouTubeServiceError(Exception):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class YouTubeNotConfiguredError(YouTubeServiceError):
    def __init__(self) -> None:
        super().__init__(
            "YOUTUBE_API_KEY is not configured on the server. Add YOUTUBE_API_KEY in "
            "Render Environment Variables (or local gitignored backend/.env) and restart the backend.",
            status_code=503,
        )


def is_youtube_configured() -> bool:
    return bool((get_settings().YOUTUBE_API_KEY or "").strip())


def validate_youtube_video_id(video_id: str) -> str:
    cleaned = (video_id or "").strip()
    if not YOUTUBE_ID_RE.match(cleaned):
        raise YouTubeServiceError(
            "Invalid YouTube video ID. Expected an 11-character YouTube video identifier.",
            status_code=400,
        )
    return cleaned


def parse_iso_duration(iso_value: str | None) -> tuple[int, str]:
    """Converts YouTube ISO-8601 duration (e.g. PT4M5S) to (seconds, label)."""
    if not iso_value:
        return 0, "0:00"
    m = ISO_DURATION_RE.match(iso_value.strip())
    if not m:
        return 0, "0:00"
    days = int(m.group("days") or 0)
    hours = int(m.group("hours") or 0) + days * 24
    minutes = int(m.group("minutes") or 0)
    seconds = int(m.group("seconds") or 0)
    total = hours * 3600 + minutes * 60 + seconds
    if hours > 0:
        return total, f"{hours}:{minutes:02d}:{seconds:02d}"
    return total, f"{minutes}:{seconds:02d}"


def _best_thumbnail(thumbnails: dict[str, Any] | None, video_id: str) -> str:
    thumbs = thumbnails or {}
    for key in ("maxres", "standard", "high", "medium", "default"):
        url = thumbs.get(key, {}).get("url")
        if url:
            return str(url)
    return f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _reputable_source_hint(channel_name: str, title: str) -> bool:
    """Flags channels/titles that appear institutional — admin must still verify."""
    hay = f"{channel_name} {title}".lower()
    keywords = (
        "dental",
        "dentist",
        "ada",
        "american dental",
        "british dental",
        "nhs",
        "mayo clinic",
        "cleveland clinic",
        "prosthodont",
        "university",
        "college",
        "school of dentistry",
        "oral health",
        "association",
        "dr.",
        "dds",
        "bds",
        "mds",
    )
    return any(k in hay for k in keywords)


def _normalize_video_item(item: dict[str, Any]) -> dict[str, Any]:
    yt_id = str(item.get("id", ""))
    snippet = item.get("snippet") or {}
    content = item.get("contentDetails") or {}
    status_info = item.get("status") or {}

    duration_seconds, duration_label = parse_iso_duration(content.get("duration"))
    privacy = str(status_info.get("privacyStatus", "public")).lower()
    upload_status = str(status_info.get("uploadStatus", "processed")).lower()
    embeddable = bool(status_info.get("embeddable", True))

    if privacy == "private" or upload_status in ("deleted", "rejected", "failed"):
        availability = "unavailable"
        embeddable = False
    elif not embeddable:
        availability = "restricted"
    else:
        availability = "available"

    channel_name = str(snippet.get("channelTitle") or "Unknown Channel")
    title = str(snippet.get("title") or "Untitled Video")

    return {
        "youtube_video_id": yt_id,
        "title": title[:220],
        "description": str(snippet.get("description") or ""),
        "thumbnail_url": _best_thumbnail(snippet.get("thumbnails"), yt_id),
        "channel_name": channel_name[:180],
        "channel_id": snippet.get("channelId"),
        "duration_seconds": duration_seconds,
        "duration_label": duration_label,
        "published_at_youtube": _parse_iso_datetime(snippet.get("publishedAt")).isoformat()
        if _parse_iso_datetime(snippet.get("publishedAt"))
        else None,
        "is_embeddable": embeddable,
        "availability_status": availability,
        "appears_reputable_source": _reputable_source_hint(channel_name, title),
    }


def _handle_google_error(resp: httpx.Response) -> None:
    if resp.status_code < 400:
        return
    reason = ""
    try:
        err_obj = resp.json().get("error", {})
        errors = err_obj.get("errors") or []
        if errors:
            reason = str(errors[0].get("reason") or "")
    except Exception:
        reason = ""

    if resp.status_code == 429 or reason in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"):
        raise YouTubeServiceError(
            "YouTube Data API daily quota has been reached. Existing approved videos in the "
            "database remain available. Please try searching again after quota resets.",
            status_code=429,
        )
    if resp.status_code == 403:
        raise YouTubeServiceError(
            "YouTube Data API request was refused (check YOUTUBE_API_KEY restrictions and "
            "confirm YouTube Data API v3 is enabled in Google Cloud Console).",
            status_code=502,
        )
    if resp.status_code == 400:
        raise YouTubeServiceError(
            "Invalid YouTube API request. Verify the query or YOUTUBE_API_KEY configuration.",
            status_code=502,
        )
    raise YouTubeServiceError(
        f"YouTube Data API returned HTTP {resp.status_code}. Please try again shortly.",
        status_code=502,
    )


def _get_api_key() -> str:
    key = (get_settings().YOUTUBE_API_KEY or "").strip()
    if not key:
        raise YouTubeNotConfiguredError()
    return key


def fetch_video_metadata(video_id: str) -> dict[str, Any]:
    """Fetches authoritative metadata for a single video via videos.list (1 quota unit)."""
    yt_id = validate_youtube_video_id(video_id)
    api_key = _get_api_key()

    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            resp = client.get(
                f"{YOUTUBE_API_BASE}/videos",
                params={
                    "part": "snippet,contentDetails,status",
                    "id": yt_id,
                    "key": api_key,
                },
            )
    except httpx.TimeoutException:
        raise YouTubeServiceError("YouTube Data API request timed out. Please try again.", status_code=504)
    except httpx.RequestError:
        raise YouTubeServiceError("Unable to reach YouTube Data API right now.", status_code=502)

    _handle_google_error(resp)
    items = resp.json().get("items") or []
    if not items:
        return {
            "youtube_video_id": yt_id,
            "title": "Unavailable YouTube Video",
            "description": "",
            "thumbnail_url": f"https://i.ytimg.com/vi/{yt_id}/hqdefault.jpg",
            "channel_name": "Unavailable",
            "channel_id": None,
            "duration_seconds": 0,
            "duration_label": "0:00",
            "published_at_youtube": None,
            "is_embeddable": False,
            "availability_status": "unavailable",
            "appears_reputable_source": False,
        }
    return _normalize_video_item(items[0])


def _cache_key(query: str, max_results: int) -> str:
    norm = f"{query.strip().lower()}|{max_results}"
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_quota_cache_stats(db: Session) -> dict[str, Any]:
    now = _utcnow()
    day_start = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
    searches_today = (
        db.query(YouTubeSearchCache)
        .filter(YouTubeSearchCache.created_at >= day_start)
        .count()
    )
    total_cached = db.query(YouTubeSearchCache).count()
    settings = get_settings()
    return {
        "api_key_configured": is_youtube_configured(),
        "cache_ttl_seconds": settings.YOUTUBE_CACHE_TTL_SECONDS,
        "daily_search_limit": settings.YOUTUBE_SEARCH_DAILY_LIMIT,
        "searches_cached_today": searches_today,
        "total_cached_queries": total_cached,
    }


def search_youtube_videos(
    db: Session,
    query: str,
    max_results: int = 8,
    refresh: bool = False,
) -> dict[str, Any]:
    """Admin-only cached search using search.list (100 units) + videos.list (1 unit)."""
    cleaned_q = query.strip()
    if len(cleaned_q) < 2:
        raise YouTubeServiceError("Search query must be at least 2 characters.", status_code=400)
    limit = max(1, min(int(max_results), 15))

    settings = get_settings()
    q_hash = _cache_key(cleaned_q, limit)
    now = _utcnow()

    cached = db.query(YouTubeSearchCache).filter(YouTubeSearchCache.query_hash == q_hash).first()
    if cached and not refresh and _as_utc(cached.expires_at) > now:
        return {
            "query": cleaned_q,
            "cached": True,
            "cached_at": _as_utc(cached.created_at).isoformat(),
            "expires_at": _as_utc(cached.expires_at).isoformat(),
            "items": json.loads(cached.response_json),
        }

    api_key = _get_api_key()

    # Enforce daily uncached search cap to prevent accidental quota exhaustion
    day_start = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)
    today_count = (
        db.query(YouTubeSearchCache)
        .filter(YouTubeSearchCache.created_at >= day_start)
        .count()
    )
    if today_count >= settings.YOUTUBE_SEARCH_DAILY_LIMIT and not cached:
        raise YouTubeServiceError(
            f"Daily admin YouTube search cap ({settings.YOUTUBE_SEARCH_DAILY_LIMIT} cached searches) reached. "
            "Browse cached results or adjust YOUTUBE_SEARCH_DAILY_LIMIT if your quota allows.",
            status_code=429,
        )

    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            search_resp = client.get(
                f"{YOUTUBE_API_BASE}/search",
                params={
                    "part": "snippet",
                    "type": "video",
                    "q": cleaned_q,
                    "maxResults": limit,
                    "videoEmbeddable": "true",
                    "safeSearch": "strict",
                    "relevanceLanguage": "en",
                    "key": api_key,
                },
            )
            _handle_google_error(search_resp)
            search_items = search_resp.json().get("items") or []
            ids = [
                it.get("id", {}).get("videoId")
                for it in search_items
                if isinstance(it.get("id"), dict) and it.get("id", {}).get("videoId")
            ]
            ids = [vid for vid in ids if YOUTUBE_ID_RE.match(str(vid))]

            normalized: list[dict[str, Any]] = []
            if ids:
                details_resp = client.get(
                    f"{YOUTUBE_API_BASE}/videos",
                    params={
                        "part": "snippet,contentDetails,status",
                        "id": ",".join(ids),
                        "key": api_key,
                    },
                )
                _handle_google_error(details_resp)
                by_id = {
                    str(it.get("id")): _normalize_video_item(it)
                    for it in (details_resp.json().get("items") or [])
                }
                for vid in ids:
                    if vid in by_id:
                        normalized.append(by_id[vid])
    except httpx.TimeoutException:
        raise YouTubeServiceError("YouTube Data API search timed out. Please try again.", status_code=504)
    except httpx.RequestError:
        raise YouTubeServiceError("Unable to reach YouTube Data API right now.", status_code=502)

    expires_at = now + timedelta(seconds=max(60, settings.YOUTUBE_CACHE_TTL_SECONDS))
    payload_str = json.dumps(normalized)

    if cached:
        cached.response_json = payload_str
        cached.created_at = now
        cached.expires_at = expires_at
    else:
        db.add(
            YouTubeSearchCache(
                query_hash=q_hash,
                query_text=cleaned_q[:240],
                max_results=limit,
                response_json=payload_str,
                expires_at=expires_at,
                created_at=now,
            )
        )
    db.commit()

    return {
        "query": cleaned_q,
        "cached": False,
        "cached_at": now.isoformat(),
        "expires_at": expires_at.isoformat(),
        "items": normalized,
    }
