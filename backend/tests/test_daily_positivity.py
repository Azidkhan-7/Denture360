"""Integration tests for Daily Positivity (Gemini API, safety, caching, rate limits, privacy)."""
from __future__ import annotations

from datetime import date
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.config import get_settings
from app.schemas.daily_positivity import (
    GeminiAffirmationPayload,
    GeminiChallengePayload,
    GeminiGratitudePromptPayload,
    GeminiThoughtPayload,
)
from app.services import gemini_positivity


def _register_user(client: TestClient, email: str, role: str = "patient", lang: str = "en") -> tuple[str, dict]:
    payload = {
        "email": email,
        "password": "StrongPassword#2026",
        "full_name": f"Test {role.title()}",
        "role": role,
        "preferred_language": lang,
    }
    if role == "doctor":
        payload["license_number"] = f"TEST-{email}"
    r = client.post("/api/v1/auth/register", json=payload)
    assert r.status_code == 201, r.text
    data = r.json()
    return data["user"]["id"], {"Authorization": f"Bearer {data['access_token']}"}


def test_gemini_structured_parsing_and_fallback(monkeypatch):
    monkeypatch.setattr(get_settings(), "GEMINI_API_KEY", "")
    # Missing key falls back cleanly across EN, HI, MR
    en_t = gemini_positivity.generate_thought(language="en", mood="happy")
    hi_t = gemini_positivity.generate_thought(language="hi", mood="okay")
    mr_t = gemini_positivity.generate_thought(language="mr", mood="low")
    assert en_t["source"] == "fallback" and len(en_t["content_text"]) >= 8
    assert hi_t["source"] == "fallback" and any("\u0900" <= ch <= "\u097f" for ch in hi_t["content_text"])
    assert mr_t["source"] == "fallback" and any("\u0900" <= ch <= "\u097f" for ch in mr_t["content_text"])

    # Invalid/failing Gemini key falls back gracefully without crashing
    monkeypatch.setattr(get_settings(), "GEMINI_API_KEY", "invalid-test-key")
    with patch.object(gemini_positivity, "_call_gemini_structured", side_effect=RuntimeError("timeout")):
        fb = gemini_positivity.generate_challenge(language="en", mood="stressed")
        assert fb["source"] == "fallback" and fb["challenge_title"]

    # Valid mocked Gemini structured response passes Pydantic validation & strips attributions
    with patch.object(
        gemini_positivity,
        "_call_gemini_structured",
        return_value=GeminiThoughtPayload(thought="Small gentle steps today bring steady comfort. — Fake Author"),
    ):
        g = gemini_positivity.generate_thought(language="en", mood="happy")
        assert g["source"] == "gemini"
        assert "Fake Author" not in g["content_text"]

    # Challenge, prompt, affirmation generators
    with patch.object(
        gemini_positivity,
        "_call_gemini_structured",
        return_value=GeminiChallengePayload(title="Calm Pause", challenge="Enjoy three slow relaxed breaths by a sunny window.", category="self_care"),
    ):
        c = gemini_positivity.generate_challenge(language="en")
        assert c["source"] == "gemini" and c["challenge_title"] == "Calm Pause"

    with patch.object(
        gemini_positivity,
        "_call_gemini_structured",
        return_value=GeminiGratitudePromptPayload(gratitude_prompt="What small moment brought warmth today?"),
    ):
        p = gemini_positivity.generate_gratitude_prompt(language="en")
        assert p["source"] == "gemini"

    with patch.object(
        gemini_positivity,
        "_call_gemini_structured",
        return_value=GeminiAffirmationPayload(affirmation="I deserve patience and warm care every day."),
    ):
        a = gemini_positivity.generate_affirmation(language="en")
        assert a["source"] == "gemini"

    # Dental discomfort keyword detector triggers notice
    assert gemini_positivity.detect_dental_concern("I have bleeding and sharp pain")
    assert not gemini_positivity.detect_dental_concern("Enjoyed a calm cup of tea")


def test_daily_positivity_full_workflow_caching_ratelimit_and_privacy(client: TestClient, monkeypatch):
    # Unauthorized access blocked
    assert client.get("/api/v1/daily-positivity/dashboard").status_code == 401
    assert client.get("/api/v1/daily-positivity/journal").status_code == 401
    assert client.post("/api/v1/daily-positivity/moods", json={"mood": "happy"}).status_code == 401

    _p1_id, p1 = _register_user(client, "pos.p1@denturecare.demo", role="patient", lang="en")
    _p2_id, p2 = _register_user(client, "pos.p2@denturecare.demo", role="patient", lang="hi")
    _doc_id, doc = _register_user(client, "pos.doc@denturecare.demo", role="doctor", lang="en")

    # Configure mock Gemini with strict daily refresh limit = 2
    monkeypatch.setattr(get_settings(), "GEMINI_API_KEY", "mock-key-for-tests")
    monkeypatch.setattr(get_settings(), "GEMINI_DAILY_REFRESH_LIMIT", 2)
    monkeypatch.setattr(get_settings(), "GEMINI_CACHE_TTL_SECONDS", 3600)

    call_count = {"n": 0}

    def _fake_thought(**_kwargs):
        call_count["n"] += 1
        return {
            "content_type": "thought",
            "content_text": f"Fresh reflection number {call_count['n']} for calm steady confidence.",
            "challenge_title": None,
            "challenge_category": None,
            "source": "gemini",
            "model_name": "gemini-2.5-flash-lite",
            "safety_notice": None,
        }

    with patch("app.routers.daily_positivity._GENERATORS", {**{
        "thought": _fake_thought,
        "challenge": gemini_positivity.generate_challenge,
        "gratitude_prompt": gemini_positivity.generate_gratitude_prompt,
        "affirmation": gemini_positivity.generate_affirmation,
    }}), patch.object(gemini_positivity, "_call_gemini_structured", side_effect=RuntimeError("skip-live")):
        # Dashboard loads and caches thought (1 Gemini call)
        d1 = client.get("/api/v1/daily-positivity/dashboard?language=en", headers=p1)
        assert d1.status_code == 200, d1.text
        dash = d1.json()
        assert dash["today_thought"]["source"] == "gemini"
        assert dash["daily_refresh_used"] == 1
        thought_id = dash["today_thought"]["id"]
        challenge_id = dash["today_challenge"]["id"]

        # Second dashboard load hits server-side cache (still 1 Gemini call!)
        d2 = client.get("/api/v1/daily-positivity/dashboard?language=en", headers=p1)
        assert d2.status_code == 200
        assert d2.json()["today_thought"]["id"] == thought_id
        assert d2.json()["today_thought"]["cached"] is True
        assert call_count["n"] == 1

        # Explicit refresh uses 2nd Gemini call
        r_ref = client.post(
            "/api/v1/daily-positivity/generate",
            headers=p1,
            json={"content_type": "thought", "language": "en", "mood": "happy", "refresh": True},
        )
        assert r_ref.status_code == 200
        assert r_ref.json()["daily_refresh_used"] == 2
        thought_id_2 = r_ref.json()["item"]["id"]
        assert thought_id_2 != thought_id

        # 3rd explicit refresh hits rate limit (429)
        r_lim = client.post(
            "/api/v1/daily-positivity/generate",
            headers=p1,
            json={"content_type": "thought", "language": "en", "refresh": True},
        )
        assert r_lim.status_code == 429

    # Favourite thought save/unsave & ownership isolation
    fav_on = client.post(f"/api/v1/daily-positivity/thoughts/{thought_id}/favorite", headers=p1)
    assert fav_on.status_code == 200 and fav_on.json()["is_favorite"] is True
    assert client.post(f"/api/v1/daily-positivity/thoughts/{thought_id}/favorite", headers=p2).status_code == 404
    assert client.post(f"/api/v1/daily-positivity/thoughts/{thought_id}/favorite", headers=doc).status_code == 404
    assert len(client.get("/api/v1/daily-positivity/favorites", headers=p1).json()) == 1
    assert len(client.get("/api/v1/daily-positivity/favorites", headers=p2).json()) == 0

    # Challenge completion + duplicate prevention + isolation
    c1 = client.post(f"/api/v1/daily-positivity/challenges/{challenge_id}/complete", headers=p1)
    assert c1.status_code == 200 and c1.json()["already_completed"] is False
    c2 = client.post(f"/api/v1/daily-positivity/challenges/{challenge_id}/complete", headers=p1)
    assert c2.status_code == 200 and c2.json()["already_completed"] is True
    assert client.post(f"/api/v1/daily-positivity/challenges/{challenge_id}/complete", headers=p2).status_code == 404
    assert len(client.get("/api/v1/daily-positivity/challenges/completed", headers=p1).json()) == 1

    # Gratitude journal CRUD (max 3 per session) & strict owner isolation
    today_str = date.today().isoformat()
    jc = client.post(
        "/api/v1/daily-positivity/journal",
        headers=p1,
        json={"session_date": today_str, "entries": ["Morning tea", "Warm chat", "Gentle walk"]},
    )
    assert jc.status_code == 201, jc.text
    entries = jc.json()["entries"]
    assert len(entries) == 3

    # 4th entry on same session blocked (409)
    j4 = client.post(
        "/api/v1/daily-positivity/journal",
        headers=p1,
        json={"session_date": today_str, "entries": ["Extra entry"]},
    )
    assert j4.status_code == 409

    # Edit & isolate from p2 and doctor
    entry_id = entries[0]["id"]
    assert client.get("/api/v1/daily-positivity/journal", headers=p2).json() == []
    assert client.get("/api/v1/daily-positivity/journal", headers=doc).json() == []
    assert client.put(f"/api/v1/daily-positivity/journal/{entry_id}", headers=p2, json={"entry_text": "hack"}).status_code == 404
    assert client.delete(f"/api/v1/daily-positivity/journal/{entry_id}", headers=doc).status_code == 404

    upd = client.put(f"/api/v1/daily-positivity/journal/{entry_id}", headers=p1, json={"entry_text": "Hot morning tea with family"})
    assert upd.status_code == 200 and upd.json()["entry_text"] == "Hot morning tea with family"
    assert client.delete(f"/api/v1/daily-positivity/journal/{entry_id}", headers=p1).status_code == 200

    # Mood check-in + safety notice for pain/bleeding + owner isolation
    m1 = client.post(
        "/api/v1/daily-positivity/moods",
        headers=p1,
        json={"mood": "happy", "note": "Calm peaceful morning"},
    )
    assert m1.status_code == 201 and m1.json()["safety_notice"] is None
    m2 = client.post(
        "/api/v1/daily-positivity/moods",
        headers=p1,
        json={"mood": "stressed", "note": "Having sharp pain and bleeding"},
    )
    assert m2.status_code == 201 and m2.json()["safety_notice"] is not None
    assert client.get("/api/v1/daily-positivity/moods?days=30", headers=p1).json()["total"] == 2
    assert client.get("/api/v1/daily-positivity/moods?days=30", headers=p2).json()["total"] == 0
    assert client.get("/api/v1/daily-positivity/moods?days=30", headers=doc).json()["total"] == 0

    # Language switching (Hindi / Marathi Devanagari fallback)
    monkeypatch.setattr(get_settings(), "GEMINI_API_KEY", "")
    hi_dash = client.get("/api/v1/daily-positivity/dashboard?language=hi", headers=p2).json()
    assert hi_dash["language"] == "hi"
    assert any("\u0900" <= ch <= "\u097f" for ch in hi_dash["today_thought"]["content_text"])

    # Real progress calculation (no fabricated counts)
    prog = client.get("/api/v1/daily-positivity/progress", headers=p1).json()
    assert prog["completed_challenges"] == 1
    assert prog["journal_entries"] == 2
    assert prog["journal_sessions"] == 1
    assert prog["saved_thoughts"] == 1
    assert prog["mood_check_ins"] == 2
    assert prog["current_streak_days"] >= 1


def test_gemini_positivity_api_error_diagnostics_and_redaction(monkeypatch, caplog):
    """APIError must log redacted HTTP status, Google status, reason, and message while falling back cleanly."""
    import logging
    from google.genai import errors as genai_errors

    fake_key = "AQ.Ab8RNPositivityKey1234567890"
    aiza_key = "AIzaSyPositivityRedaction12345678"
    monkeypatch.setattr(get_settings(), "GEMINI_API_KEY", fake_key)
    monkeypatch.setattr(get_settings(), "GEMINI_MODEL", "gemini-2.5-flash-lite")

    err_payload = {
        "error": {
            "code": 403,
            "status": "PERMISSION_DENIED",
            "message": (
                f"API key denied for {fake_key} and {aiza_key} "
                "Authorization: Bearer bearer_secret_val x-goog-api-key=xg_secret_val "
                "email=user@example.com phone=+1-555-234-5678 "
                "uid=123e4567-e89b-12d3-a456-426614174000"
            ),
            "details": [
                {
                    "@type": "type.googleapis.com/google.rpc.ErrorInfo",
                    "reason": "API_KEY_INVALID",
                    "domain": "googleapis.com",
                }
            ],
        }
    }
    api_err = genai_errors.ClientError(403, err_payload)

    class _BoomModels:
        def generate_content(self, **_kwargs):
            raise api_err

    class _BoomClient:
        def __init__(self, **_kwargs):
            self.models = _BoomModels()

    with caplog.at_level(logging.WARNING, logger="denture360.daily_positivity"), \
         patch("google.genai.Client", _BoomClient):
        result = gemini_positivity.generate_thought(language="en", mood="happy")

    assert result["source"] == "fallback"
    assert result["model_name"] is None
    assert len(result["content_text"]) >= 8

    log_text = caplog.text
    assert "http_status=403" in log_text
    assert "google_status=PERMISSION_DENIED" in log_text
    assert "reason=API_KEY_INVALID" in log_text
    assert "[REDACTED_KEY]" in log_text
    assert "[REDACTED_EMAIL]" in log_text
    assert "[REDACTED_NUMBER]" in log_text
    assert "[REDACTED_ID]" in log_text
    for secret in (
        fake_key,
        aiza_key,
        "bearer_secret_val",
        "xg_secret_val",
        "user@example.com",
        "555-234-5678",
        "123e4567-e89b-12d3-a456-426614174000",
    ):
        assert secret not in log_text, f"Unredacted value leaked: {secret}"

    # Verify prompt echo marker is also fully redacted
    prompt_echo_err = genai_errors.ClientError(
        400,
        {
            "error": {
                "code": 400,
                "status": "INVALID_ARGUMENT",
                "message": "Bad input: Current reflection mood: low. Private phrase",
                "details": [{"fieldViolations": [{"field": "contents"}]}],
            }
        },
    )

    class _EchoModels:
        def generate_content(self, **_kwargs):
            raise prompt_echo_err

    class _EchoClient:
        def __init__(self, **_kwargs):
            self.models = _EchoModels()

    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="denture360.daily_positivity"), \
         patch("google.genai.Client", _EchoClient):
        echo_res = gemini_positivity.generate_thought(language="en", mood="low")
    assert echo_res["source"] == "fallback"
    assert "reason=fieldViolations" in caplog.text
    assert "[REDACTED_PROMPT_CONTENT]" in caplog.text
    assert "Private phrase" not in caplog.text
