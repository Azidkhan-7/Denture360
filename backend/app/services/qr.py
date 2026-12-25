from __future__ import annotations

from datetime import date
import secrets


def generate_patient_code() -> str:
    return f"DCC-{secrets.token_hex(3).upper()}"


def generate_consent_code() -> str:
    return f"CARE-{secrets.token_hex(3).upper()}"


def generate_denture_code() -> str:
    return f"DEN-{secrets.token_hex(3).upper()}"


def generate_qr_token_value() -> str:
    # Opaque random identifier only — zero PHI is ever embedded inside QR payloads.
    return f"dcc:qr:{secrets.token_urlsafe(32)}"


def parse_qr_payload(raw_input: str) -> str:
    cleaned = raw_input.strip()
    if cleaned.startswith("dcc:qr:"):
        return cleaned
    return f"dcc:qr:{cleaned}" if not cleaned.startswith("http") else cleaned


def calculate_age(dob: date | None) -> int | None:
    if not dob:
        return None
    today = date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
