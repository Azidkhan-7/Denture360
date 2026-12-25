from app.adapters.notifications.base import NotificationAdapter, NotificationPayload
from app.adapters.notifications.dev_adapter import DevNotificationAdapter


def get_notification_adapter() -> NotificationAdapter:
    # Phase 1 uses clearly labeled development persistence adapter.
    # Swap in Firebase Cloud Messaging HTTP v1 adapter when FCM credentials are configured.
    return DevNotificationAdapter()


__all__ = ["NotificationAdapter", "NotificationPayload", "DevNotificationAdapter", "get_notification_adapter"]
