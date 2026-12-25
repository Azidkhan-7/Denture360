from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional

from sqlalchemy.orm import Session


@dataclass
class NotificationPayload:
    user_id: str
    category: str
    title: str
    body: str
    severity: str = "info"
    is_simulated: bool = False
    metadata: Optional[dict] = None


class NotificationAdapter(ABC):
    channel_name: str

    @abstractmethod
    def dispatch(self, db: Session, payload: NotificationPayload):
        raise NotImplementedError
