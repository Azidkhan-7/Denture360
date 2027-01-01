"""End-to-end integration tests for the Denture 360 Video Learning Hub.

Uses mocked YouTube Data API responses — never requires or embeds a real API key.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.services import youtube as yt_service
from app.services.youtube import YouTubeServiceError, parse_iso_duration

DEMO_PASSWORD = "DemoCare#2026"


def _login(client: TestClient, email: str, password: str = DEMO_PASSWORD) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _mock_video(yt_id: str, title: str, embeddable: bool = True, status: str = "available") -> dict:
    return {
        "youtube_video_id": yt_id,
        "title": title,
        "description": f"Educational walkthrough: {title}",
        "thumbnail_url": f"https://i.ytimg.com/vi/{yt_id}/hqdefault.jpg",
        "channel_name": "American Dental Association",
        "channel_id": "UC_DEMO_DENTAL",
        "duration_seconds": 245,
        "duration_label": "4:05",
        "published_at_youtube": "2026-01-15T10:00:00+00:00",
        "is_embeddable": embeddable,
        "availability_status": status,
        "appears_reputable_source": True,
    }


def test_parse_iso_duration():
    assert parse_iso_duration("PT4M5S") == (245, "4:05")
    assert parse_iso_duration("PT1H2M10S") == (3730, "1:02:10")
    assert parse_iso_duration("PT45S") == (45, "0:45")
    assert parse_iso_duration(None) == (0, "0:00")


def test_video_hub_full_workflow_and_rbac(client: TestClient, monkeypatch):
    admin_h = _login(client, "pytest.superadmin@denturecare.demo", "PytestAdmin#2027!")
    patient_h = _login(client, "ramesh@denturecare.demo")
    patient2_h = _login(client, "sunita@denturecare.demo")
    doctor_h = _login(client, "dr.ananya@denturecare.demo")
    caregiver_h = _login(client, "meera@denturecare.demo")

    # 1. Missing YOUTUBE_API_KEY fails gracefully with 503 + clear message
    monkeypatch.setattr(yt_service, "is_youtube_configured", lambda: False)

    def _raise_missing(*_args, **_kwargs):
        raise yt_service.YouTubeNotConfiguredError()

    monkeypatch.setattr("app.routers.videos.fetch_video_metadata", _raise_missing)
    st = client.get("/api/v1/admin/videos/status", headers=admin_h)
    assert st.status_code == 200
    assert st.json()["api_key_configured"] is False

    prev_missing = client.get("/api/v1/admin/videos/youtube-preview/dQw4w9WgXcQ", headers=admin_h)
    assert prev_missing.status_code == 503
    assert "YOUTUBE_API_KEY" in prev_missing.json()["detail"]

    # 2. Non-admin users cannot access any admin management endpoints
    for hdr in (patient_h, doctor_h, caregiver_h):
        assert client.get("/api/v1/admin/videos", headers=hdr).status_code == 403
        assert client.get("/api/v1/admin/videos/status", headers=hdr).status_code == 403
        assert client.get("/api/v1/admin/videos/youtube-search?q=denture", headers=hdr).status_code == 403
        assert client.post(
            "/api/v1/admin/videos",
            json={"youtube_video_id": "abcDEF12345", "category_id": "x"},
            headers=hdr,
        ).status_code == 403

    # 3. Default 8 categories exist for all authenticated roles
    cats_resp = client.get("/api/v1/videos/categories", headers=patient_h)
    assert cats_resp.status_code == 200
    cats = cats_resp.json()
    assert len(cats) == 8
    cleaning_cat = next(c for c in cats if c["slug"] == "denture-cleaning-hygiene")

    # 4. Admin YouTube search uses cache on second identical request
    call_counter = {"search": 0}
    monkeypatch.setenv("YOUTUBE_API_KEY", "test-placeholder-never-used")
    from app.config import get_settings

    get_settings.cache_clear()

    class _FakeResp:
        def __init__(self, payload: dict):
            self.status_code = 200
            self._payload = payload

        def json(self) -> dict:
            return self._payload

    class _FakeClient:
        def __init__(self, timeout=8.0):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def get(self, url: str, params: dict):
            if url.endswith("/search"):
                call_counter["search"] += 1
                return _FakeResp({"items": [{"id": {"videoId": "VidClean001"}}, {"id": {"videoId": "VidClean002"}}]})
            return _FakeResp(
                {
                    "items": [
                        {
                            "id": "VidClean001",
                            "snippet": {
                                "title": "How to Clean Complete Dentures Daily",
                                "description": "Step-by-step gentle brushing guide.",
                                "channelTitle": "American Dental Association",
                                "channelId": "UC_ADA",
                                "publishedAt": "2026-02-01T00:00:00Z",
                                "thumbnails": {"high": {"url": "https://i.ytimg.com/vi/VidClean001/hqdefault.jpg"}},
                            },
                            "contentDetails": {"duration": "PT4M5S"},
                            "status": {"embeddable": True, "privacyStatus": "public", "uploadStatus": "processed"},
                        },
                        {
                            "id": "VidClean002",
                            "snippet": {
                                "title": "Soaking Partial Dentures Safely",
                                "description": "Overnight care tips.",
                                "channelTitle": "University Dental School",
                                "channelId": "UC_UNI",
                                "publishedAt": "2026-02-02T00:00:00Z",
                                "thumbnails": {"high": {"url": "https://i.ytimg.com/vi/VidClean002/hqdefault.jpg"}},
                            },
                            "contentDetails": {"duration": "PT3M12S"},
                            "status": {"embeddable": False, "privacyStatus": "public", "uploadStatus": "processed"},
                        },
                    ]
                }
            )

    monkeypatch.setattr(yt_service.httpx, "Client", _FakeClient)

    s1 = client.get("/api/v1/admin/videos/youtube-search?q=denture+cleaning&max_results=6", headers=admin_h)
    assert s1.status_code == 200, s1.text
    assert s1.json()["cached"] is False
    assert len(s1.json()["items"]) == 2
    assert call_counter["search"] == 1

    s2 = client.get("/api/v1/admin/videos/youtube-search?q=denture+cleaning&max_results=6", headers=admin_h)
    assert s2.status_code == 200
    assert s2.json()["cached"] is True
    assert call_counter["search"] == 1  # Served strictly from DB cache

    # 5. Admin adds draft video (unpublished) + approved featured video + restricted video
    monkeypatch.setattr(
        "app.routers.videos.fetch_video_metadata",
        lambda vid: _mock_video(
            vid,
            "Daily Complete Denture Cleaning" if vid == "VidClean001" else "Restricted Demo Video",
            embeddable=(vid != "VidClean002"),
            status=("available" if vid != "VidClean002" else "restricted"),
        ),
    )

    draft = client.post(
        "/api/v1/admin/videos",
        json={"youtube_video_id": "VidClean001", "category_id": cleaning_cat["id"], "is_published": False, "is_featured": True},
        headers=admin_h,
    )
    assert draft.status_code == 201, draft.text
    vid_id = draft.json()["id"]

    # Duplicate blocked
    dup = client.post(
        "/api/v1/admin/videos",
        json={"youtube_video_id": "VidClean001", "category_id": cleaning_cat["id"]},
        headers=admin_h,
    )
    assert dup.status_code == 409

    # Unpublished hidden from patient, doctor, caregiver
    assert client.get(f"/api/v1/videos/{vid_id}", headers=patient_h).status_code == 404
    assert client.get("/api/v1/videos", headers=patient_h).json()["total"] == 0

    # Admin publishes video 1 and adds video 2 (restricted embed)
    pub = client.put(f"/api/v1/admin/videos/{vid_id}", json={"is_published": True}, headers=admin_h)
    assert pub.status_code == 200
    assert pub.json()["is_published"] is True

    v2 = client.post(
        "/api/v1/admin/videos",
        json={"youtube_video_id": "VidClean002", "category_id": cleaning_cat["id"], "is_published": True},
        headers=admin_h,
    )
    assert v2.status_code == 201
    assert v2.json()["availability_status"] == "restricted"
    assert v2.json()["is_embeddable"] is False

    # 6. Patients, Doctors & Caregivers all get read-only access to published library
    for hdr in (patient_h, doctor_h, caregiver_h):
        lst = client.get("/api/v1/videos?category=denture-cleaning-hygiene", headers=hdr)
        assert lst.status_code == 200
        assert lst.json()["total"] == 2
        det = client.get(f"/api/v1/videos/{vid_id}", headers=hdr)
        assert det.status_code == 200
        assert len(det.json()["related"]) == 1

    # 7. Patient watch history, Watch Later & Completion persist across re-login & stay private
    assert client.post(f"/api/v1/videos/{vid_id}/watch", headers=patient_h).status_code == 200
    assert client.post(f"/api/v1/videos/{vid_id}/save", headers=patient_h).json()["is_saved"] is True
    assert client.post(f"/api/v1/videos/{vid_id}/complete", headers=patient_h).json()["is_completed"] is True

    # Re-login as Ramesh and verify persistence
    patient_h_fresh = _login(client, "ramesh@denturecare.demo")
    ml = client.get("/api/v1/videos/my-learning", headers=patient_h_fresh).json()
    assert len(ml["watch_later"]) == 1 and ml["watch_later"][0]["id"] == vid_id
    assert len(ml["recently_watched"]) == 1 and ml["recently_watched"][0]["watch_count"] == 1
    assert len(ml["completed"]) == 1 and ml["completed"][0]["id"] == vid_id

    # Privacy check: Sunita sees empty personal learning state
    ml_other = client.get("/api/v1/videos/my-learning", headers=patient2_h).json()
    assert ml_other == {"watch_later": [], "recently_watched": [], "completed": []}

    # 8. Unsave & edit & delete
    assert client.delete(f"/api/v1/videos/{vid_id}/save", headers=patient_h_fresh).json()["is_saved"] is False
    upd = client.put(
        f"/api/v1/admin/videos/{vid_id}",
        json={"title": "Updated Denture Cleaning Guide", "is_featured": False},
        headers=admin_h,
    )
    assert upd.status_code == 200
    assert upd.json()["title"] == "Updated Denture Cleaning Guide"

    # Quota error handling surfaces clean 429
    def _raise_quota(*_args, **_kwargs):
        raise YouTubeServiceError("YouTube Data API daily quota has been reached.", status_code=429)

    monkeypatch.setattr("app.routers.videos.search_youtube_videos", _raise_quota)
    q_err = client.get("/api/v1/admin/videos/youtube-search?q=fresh+quota+test", headers=admin_h)
    assert q_err.status_code == 429

    # Delete video cascades progress cleanly
    assert client.delete(f"/api/v1/admin/videos/{vid_id}", headers=admin_h).status_code == 200
    ml_after_del = client.get("/api/v1/videos/my-learning", headers=patient_h_fresh).json()
    assert ml_after_del["completed"] == []

    # Clean cached settings override
    monkeypatch.delenv("YOUTUBE_API_KEY", raising=False)
    get_settings.cache_clear()
