"""Development notification adapter (persists in DB; ready for FCM v1 swap)."""

from __future__ import annotations

import json

from sqlalchemy.orm import Session

from app.adapters.notifications.base import NotificationAdapter, NotificationPayload
from app.models import Notification


class DevNotificationAdapter(NotificationAdapter):
    channel_name = "in_app_dev"

    def dispatch(self, db: Session, payload: NotificationPayload) -> Notification:
        record = Notification(
            user_id=payload.user_id,
            category=payload.category,
            title=payload.title,
            body=payload.body,
            severity=payload.severity,
            delivery_channel=self.channel_name,
            is_read=False,
            is_simulated=payload.is_simulated,
            metadata_json=json.dumps(payload.metadata) if payload.metadata else None,
        )
        db.add(record)
        db.flush()
        return record
