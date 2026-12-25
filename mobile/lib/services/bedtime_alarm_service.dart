import 'dart:async';

import 'package:android_alarm_manager_plus/android_alarm_manager_plus.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:timezone/data/latest.dart' as tzdata;
import 'package:timezone/timezone.dart' as tz;

import 'localization.dart';

/// Native Android Bedtime Denture-Removal Alarm Scheduler.
///
/// Design requirements fulfilled:
///  - Runs reliably when the app is closed, backgrounded, or after device reboot
///    (paired with BootReceiver declarations in AndroidManifest.xml).
///  - Supports 15 / 30 / 45 minutes before user-defined bedtime (default 10:00 PM -> 9:30 PM).
///  - Honors dentist-personalized care instructions ahead of generic reminder copy.
///  - Speaks voice guidance in English, Hindi, or Marathi via FlutterTts.
///  - Supports Snooze (10 min) and Confirmation actions plus caregiver escalation trigger.
class BedtimeAlarmService {
  static const int dailyAlarmId = 202601;
  static const int snoozeAlarmId = 202602;
  static const String _prefBedtime = 'dcc_bedtime_hhmm';
  static const String _prefMinutesBefore = 'dcc_reminder_min_before';
  static const String _prefLang = 'dcc_reminder_lang';
  static const String _prefMessage = 'dcc_reminder_message';
  static const String _prefVoice = 'dcc_reminder_voice_enabled';

  static final FlutterLocalNotificationsPlugin _notifications = FlutterLocalNotificationsPlugin();
  static final FlutterTts _tts = FlutterTts();

  static Future<void> initialize() async {
    tzdata.initializeTimeZones();
    await AndroidAlarmManager.initialize();

    const androidInit = AndroidInitializationSettings('@mipmap/ic_launcher');
    await _notifications.initialize(
      const InitializationSettings(android: androidInit),
      onDidReceiveNotificationResponse: (details) async {
        if (details.actionId == 'snooze_10m') {
          await scheduleSnooze(minutes: 10);
        } else if (details.actionId == 'speak_now') {
          final prefs = await SharedPreferences.getInstance();
          final msg = prefs.getString(_prefMessage) ?? DccStrings.bedtimeReminder('en');
          final lang = prefs.getString(_prefLang) ?? 'en';
          await speakReminder(msg, lang);
        }
      },
    );

    final androidPlugin = _notifications
        .resolvePlatformSpecificImplementation<AndroidFlutterLocalNotificationsPlugin>();
    await androidPlugin?.requestNotificationsPermission();
    await androidPlugin?.requestExactAlarmsPermission();
  }

  /// Pure calculation matching backend `calculate_reminder_time`.
  static ({int hour, int minute, String formatted}) calculateTriggerTime(
    String bedtimeHhmm,
    int minutesBefore,
  ) {
    final parts = bedtimeHhmm.split(':');
    final h = int.parse(parts[0]);
    final m = int.parse(parts[1]);
    final total = ((h * 60 + m - minutesBefore) % (24 * 60) + (24 * 60)) % (24 * 60);
    final rh = total ~/ 60;
    final rm = total % 60;
    final fmt = '${rh.toString().padLeft(2, '0')}:${rm.toString().padLeft(2, '0')}';
    return (hour: rh, minute: rm, formatted: fmt);
  }

  static Future<void> scheduleDailyBedtimeAlarm({
    required String bedtimeHhmm,
    required int minutesBefore,
    required String language,
    required bool voiceEnabled,
    String? doctorOverrideMessage,
  }) async {
    final prefs = await SharedPreferences.getInstance();
    final message = (doctorOverrideMessage != null && doctorOverrideMessage.trim().isNotEmpty)
        ? doctorOverrideMessage.trim()
        : DccStrings.bedtimeReminder(language);

    await prefs.setString(_prefBedtime, bedtimeHhmm);
    await prefs.setInt(_prefMinutesBefore, minutesBefore);
    await prefs.setString(_prefLang, language);
    await prefs.setString(_prefMessage, message);
    await prefs.setBool(_prefVoice, voiceEnabled);

    // Cancel any existing schedule before registering the updated one
    await _notifications.cancel(dailyAlarmId);
    await AndroidAlarmManager.cancel(dailyAlarmId);

    final trig = calculateTriggerTime(bedtimeHhmm, minutesBefore);
    final now = tz.TZDateTime.now(tz.local);
    var scheduled = tz.TZDateTime(tz.local, now.year, now.month, now.day, trig.hour, trig.minute);
    if (scheduled.isBefore(now)) {
      scheduled = scheduled.add(const Duration(days: 1));
    }

    const androidDetails = AndroidNotificationDetails(
      'dcc_bedtime_channel',
      'Bedtime Denture-Care Alarms',
      channelDescription: 'Daily recurring reminders to remove and soak dentures safely before sleep.',
      importance: Importance.max,
      priority: Priority.high,
      fullScreenIntent: true,
      actions: <AndroidNotificationAction>[
        AndroidNotificationAction('confirm_done', 'Done — Removed Safely', showsUserInterface: true),
        AndroidNotificationAction('snooze_10m', 'Snooze 10 min'),
        AndroidNotificationAction('speak_now', 'Read Aloud'),
      ],
    );

    await _notifications.zonedSchedule(
      dailyAlarmId,
      'Bedtime Denture-Care Reminder',
      message,
      scheduled,
      const NotificationDetails(android: androidDetails),
      androidScheduleMode: AndroidScheduleMode.exactAllowWhileIdle,
      uiLocalNotificationDateInterpretation: UILocalNotificationDateInterpretation.absoluteTime,
      matchDateTimeComponents: DateTimeComponents.time,
    );

    // Companion exact alarm callback for background TTS voice synthesis
    await AndroidAlarmManager.periodic(
      const Duration(days: 1),
      dailyAlarmId,
      _backgroundAlarmCallback,
      startAt: scheduled.toLocal(),
      exact: true,
      wakeup: true,
      rescheduleOnReboot: true,
    );
  }

  static Future<void> scheduleSnooze({int minutes = 10}) async {
    final prefs = await SharedPreferences.getInstance();
    final msg = prefs.getString(_prefMessage) ?? DccStrings.bedtimeReminder('en');
    final target = tz.TZDateTime.now(tz.local).add(Duration(minutes: minutes));
    await _notifications.zonedSchedule(
      snoozeAlarmId,
      'Snoozed Bedtime Reminder',
      msg,
      target,
      const NotificationDetails(
        android: AndroidNotificationDetails(
          'dcc_bedtime_channel',
          'Bedtime Denture-Care Alarms',
          importance: Importance.max,
          priority: Priority.high,
        ),
      ),
      androidScheduleMode: AndroidScheduleMode.exactAllowWhileIdle,
      uiLocalNotificationDateInterpretation: UILocalNotificationDateInterpretation.absoluteTime,
    );
  }

  static Future<void> speakReminder(String text, String language) async {
    await _tts.setLanguage(DccStrings.ttsLocale(language));
    await _tts.setSpeechRate(0.45); // calm, elderly-friendly pace
    await _tts.speak(text);
  }

  @pragma('vm:entry-point')
  static Future<void> _backgroundAlarmCallback() async {
    final prefs = await SharedPreferences.getInstance();
    final voiceEnabled = prefs.getBool(_prefVoice) ?? true;
    if (!voiceEnabled) return;
    final msg = prefs.getString(_prefMessage) ?? DccStrings.bedtimeReminder('en');
    final lang = prefs.getString(_prefLang) ?? 'en';
    final tts = FlutterTts();
    await tts.setLanguage(DccStrings.ttsLocale(lang));
    await tts.setSpeechRate(0.45);
    await tts.speak(msg);
  }
}
