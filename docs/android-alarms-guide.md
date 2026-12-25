# Native Android Bedtime Denture-Removal Alarm Guide

The Flutter patient app implements bedtime reminders in `mobile/lib/services/bedtime_alarm_service.dart` using native Android scheduling plugins—never a JS timer or web-only notification.

## Permissions Declared (`mobile/android/app/src/main/AndroidManifest.xml`)

- `POST_NOTIFICATIONS` (Android 13+)
- `SCHEDULE_EXACT_ALARM` / `USE_EXACT_ALARM` (exact bedside reminder timing)
- `RECEIVE_BOOT_COMPLETED` (reschedule after phone restart)
- `WAKE_LOCK` & `VIBRATE`

## Verification Checklist on Physical Android Device / Emulator

1. **App Closed:** Set bedtime 2 minutes ahead + choose interval → force-close app → verify full-priority notification and TTS speech trigger on time.
2. **Background / Doze Mode:** Lock screen and verify `AndroidScheduleMode.exactAllowWhileIdle` wakes the notification channel.
3. **Device Restart:** Reboot Android device → verify `ScheduledNotificationBootReceiver` and `RebootBroadcastReceiver` re-register the daily alarm automatically.
4. **Schedule Change:** Update bedtime from 10:00 PM → 10:30 PM → verify previous alarm ID `202601` is cancelled and rescheduled cleanly.
5. **Multilingual Voice:** Test English (`en-IN`), Hindi (`hi-IN`), and Marathi (`mr-IN`) TTS packs on device.
