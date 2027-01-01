"""Secure, idempotent, backend-only bootstrap CLI for the Denture360 Super Admin.

Usage (from `backend/`):
    # Option 1 — Environment variable (recommended for Render one-off shell)
    SUPER_ADMIN_INITIAL_PASSWORD='<strong-password>' python -m app.bootstrap_super_admin

    # Option 2 — Interactive masked prompt (TTY)
    python -m app.bootstrap_super_admin

    # Preview without modifying the database
    python -m app.bootstrap_super_admin --dry-run

Security guarantees:
- Zero hardcoded passwords or credentials.
- Never accepts password as a CLI argument (avoids shell history / process list leaks).
- Never prints password, password hash, JWT secret, or database URL.
- Uses existing `app.security.hash_password` (bcrypt, 12 rounds).
- Strict idempotency: never overwrites an existing user's password or escalates another role.
"""

from __future__ import annotations

import argparse
import getpass
import os
import re
import sys

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import User
from app.security import hash_password
from app.services.audit import record_audit_log

SUPER_ADMIN_CODE = "D360-ADMIN-001"
SUPER_ADMIN_EMAIL = "azidkhan169@gmail.com"
SUPER_ADMIN_ROLE = "SUPER_ADMIN"
DEFAULT_FULL_NAME = "Denture 360 Super Admin"


def validate_password_policy(password: str) -> str | None:
    if len(password) < 12:
        return "Password must be at least 12 characters long."
    if len(password) > 128:
        return "Password must be 128 characters or fewer."
    if not re.search(r"[A-Z]", password):
        return "Password must include at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return "Password must include at least one lowercase letter."
    if not re.search(r"\d", password):
        return "Password must include at least one digit."
    if not re.search(r"[^A-Za-z0-9]", password):
        return "Password must include at least one special character."
    return None


def _resolve_initial_password() -> str:
    env_pw = os.environ.get("SUPER_ADMIN_INITIAL_PASSWORD")
    if env_pw is not None and env_pw != "":
        return env_pw

    if sys.stdin.isatty():
        pw1 = getpass.getpass("Enter initial SUPER_ADMIN password (hidden): ")
        pw2 = getpass.getpass("Confirm initial SUPER_ADMIN password (hidden): ")
        if pw1 != pw2:
            raise ValueError("Passwords do not match.")
        return pw1

    raise RuntimeError(
        "No password source available. Set SUPER_ADMIN_INITIAL_PASSWORD in the environment "
        "or run this command in an interactive terminal."
    )


def bootstrap_super_admin(
    db: Session,
    *,
    password: str | None = None,
    full_name: str | None = None,
    dry_run: bool = False,
) -> dict[str, str]:
    """Idempotently creates the canonical SUPER_ADMIN account without overwriting existing users."""
    target_email = SUPER_ADMIN_EMAIL.lower().strip()
    target_code = SUPER_ADMIN_CODE.strip()
    resolved_name = (full_name or os.environ.get("SUPER_ADMIN_FULL_NAME") or DEFAULT_FULL_NAME).strip()

    existing_by_email = db.query(User).filter(User.email == target_email).first()
    existing_by_code = db.query(User).filter(User.admin_code == target_code).first()

    # Conflict checks — refuse silent role escalation or cross-account collision
    if existing_by_email and existing_by_email.role != SUPER_ADMIN_ROLE:
        raise RuntimeError(
            "An account with the target Super Admin email already exists with a different role. "
            "Refusing to escalate or overwrite an existing account."
        )
    if existing_by_code and existing_by_code.email.lower() != target_email:
        raise RuntimeError(
            f"Admin ID {target_code} is already assigned to another account. "
            "Refusing to overwrite."
        )
    if existing_by_email or existing_by_code:
        existing = existing_by_email or existing_by_code
        if existing.admin_code and existing.admin_code != target_code:
            raise RuntimeError(
                "Target Super Admin email exists with a different admin_code. Refusing to overwrite."
            )
        return {
            "status": "skipped_exists",
            "admin_code": existing.admin_code or target_code,
            "role": existing.role,
        }

    if dry_run:
        return {
            "status": "would_create",
            "admin_code": target_code,
            "role": SUPER_ADMIN_ROLE,
        }

    if password is None:
        raise RuntimeError("Password is required to create the Super Admin account.")

    policy_error = validate_password_policy(password)
    if policy_error:
        raise ValueError(policy_error)

    user = User(
        email=target_email,
        password_hash=hash_password(password),
        full_name=resolved_name,
        role=SUPER_ADMIN_ROLE,
        admin_code=target_code,
        preferred_language="en",
        is_active=True,
        is_sample_data=False,
    )
    db.add(user)
    db.flush()

    record_audit_log(
        db,
        action="admin.super_admin_bootstrapped",
        entity_type="user",
        actor_user_id=user.id,
        entity_id=user.id,
        details={"admin_code": target_code, "role": SUPER_ADMIN_ROLE},
    )
    db.commit()
    return {
        "status": "created",
        "admin_code": target_code,
        "role": SUPER_ADMIN_ROLE,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Idempotently bootstrap the Denture360 SUPER_ADMIN account.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Check whether the SUPER_ADMIN account exists without modifying the database.",
    )
    args = parser.parse_args(argv)

    db = SessionLocal()
    try:
        if args.dry_run:
            result = bootstrap_super_admin(db, dry_run=True)
            print(f"DRY_RUN: status={result['status']} admin_code={result['admin_code']} role={result['role']}")
            return 0

        # Check existence before prompting for password
        preview = bootstrap_super_admin(db, dry_run=True)
        if preview["status"] == "skipped_exists":
            print(
                f"SKIPPED: Super Admin {preview['admin_code']} already exists — "
                "existing password and account left untouched."
            )
            return 0

        pw = _resolve_initial_password()
        result = bootstrap_super_admin(db, password=pw, dry_run=False)
        # Clear local variable reference promptly
        pw = ""
        print(f"SUCCESS: status={result['status']} admin_code={result['admin_code']} role={result['role']}")
        return 0
    except Exception as exc:
        db.rollback()
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
