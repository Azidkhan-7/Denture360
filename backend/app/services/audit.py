from __future__ import annotations

import json
from typing import Optional

from sqlalchemy.orm import Session

from app.models import AuditLog


def record_audit_log(
    db: Session,
    *,
    action: str,
    entity_type: str,
    actor_user_id: Optional[str] = None,
    entity_id: Optional[str] = None,
    outcome: str = "success",
    details: Optional[dict] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        outcome=outcome,
        details_json=json.dumps(details) if details else None,
        ip_address=ip_address,
    )
    db.add(entry)
    db.flush()
    return entry
