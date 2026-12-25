import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:lucide_icons/lucide_icons.dart';
import 'package:qr_flutter/qr_flutter.dart';
import 'package:share_plus/share_plus.dart';

import '../services/api_client.dart';
import '../services/bedtime_alarm_service.dart';
import '../services/localization.dart';
import '../theme.dart';

/// Root Patient Shell housing screens 6 through 22 from the master specification:
///  6. Dashboard            14. Daily Activity
///  7. My Profile           15. Discomfort Reporting
///  8. My Denture           16. Learning Centre
///  9. Dental History       17. Daily Dose of Positivity
/// 10. My Doctor            18. Find My Denture (Simulated RFID)
/// 11. Appointments         19. My QR Code (Zero PHI)
/// 12. Hygiene Checklist    20. Caregiver Connection
/// 13. Sleep Reminder       21. Notification Centre
///                          22. Settings
class PatientHomeShell extends StatefulWidget {
  final ApiClient api;
  final VoidCallback onLogout;
  final ValueChanged<bool> onToggleLargeMode;
  final bool largeMode;

  const PatientHomeShell({
    super.key,
    required this.api,
    required this.onLogout,
    required this.onToggleLargeMode,
    required this.largeMode,
  });

  @override
  State<PatientHomeShell> createState() => _PatientHomeShellState();
}

class _PatientHomeShellState extends State<PatientHomeShell> {
  int _tab = 0;
  Map<String, dynamic>? _profile;
  Map<String, dynamic>? _tasks;
  Map<String, dynamic>? _sleep;
  Map<String, dynamic>? _positivity;
  List<dynamic> _appointments = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    try {
      final p = await widget.api.request('GET', '/patients/me') as Map<String, dynamic>;
      final t = await widget.api.request('GET', '/tasks/today') as Map<String, dynamic>;
      final s = await widget.api.request('GET', '/sleep-schedule') as Map<String, dynamic>;
      final pos = await widget.api.request('GET', '/positivity/today') as Map<String, dynamic>;
      final ap = await widget.api.request('GET', '/appointments') as List<dynamic>;
      if (mounted) {
        setState(() {
          _profile = p;
          _tasks = t;
          _sleep = s;
          _positivity = pos;
          _appointments = ap;
          _loading = false;
        });
      }
      // Keep native Android alarm synced whenever profile loads
      await BedtimeAlarmService.scheduleDailyBedtimeAlarm(
        bedtimeHhmm: s['bedtime'] as String,
        minutesBefore: s['reminder_minutes_before'] as int,
        language: s['voice_language'] as String,
        voiceEnabled: s['voice_enabled'] as bool,
        doctorOverrideMessage: s['doctor_override_message'] as String?,
      );
    } catch (_) {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _push(Widget screen) {
    Navigator.of(context).push(MaterialPageRoute(builder: (_) => screen)).then((_) => _load());
  }

  @override
  Widget build(BuildContext context) {
    final pages = [
      _buildDashboard(),
      HygieneChecklistScreen(api: widget.api, onChanged: _load),
      SleepReminderSettingsScreen(api: widget.api, onSaved: _load),
      PositivityScreen(api: widget.api),
      _buildMoreHub(),
    ];

    return Scaffold(
      body: _loading
          ? const Center(child: CircularProgressIndicator(color: DccColors.deepTeal))
          : IndexedStack(index: _tab, children: pages),
      bottomNavigationBar: NavigationBar(
        backgroundColor: Colors.white,
        indicatorColor: DccColors.lightMint,
        selectedIndex: _tab,
        onDestinationSelected: (i) => setState(() => _tab = i),
        destinations: const [
          NavigationDestination(icon: Icon(LucideIcons.home), label: 'Today'),
          NavigationDestination(icon: Icon(LucideIcons.checkSquare), label: 'Hygiene'),
          NavigationDestination(icon: Icon(LucideIcons.moon), label: 'Bedtime'),
          NavigationDestination(icon: Icon(LucideIcons.sun), label: 'Positivity'),
          NavigationDestination(icon: Icon(LucideIcons.layoutGrid), label: 'More'),
        ],
      ),
    );
  }

  Widget _buildDashboard() {
    final name = (_profile?['full_name'] as String? ?? 'Friend').split(' ').first;
    final dateStr = DateFormat('EEEE, d MMMM').format(DateTime.now());
    final done = _tasks?['counts']?['completed'] ?? 0;
    final total = _tasks?['total'] ?? 0;
    final remTime = _sleep?['calculated_reminder_time'] ?? '21:30';
    final lang = _profile?['preferred_language'] as String? ?? 'en';
    final todayMsg = _positivity?['today'] == null
        ? 'Every new day is another chance to smile.'
        : (_positivity!['today']['message_$lang'] ?? _positivity!['today']['message_en']) as String;
    final nextAppt = _appointments.isNotEmpty ? _appointments.first as Map<String, dynamic> : null;

    return SafeArea(
      child: RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('Hello, $name', style: Theme.of(context).textTheme.headlineMedium),
                    Text(dateStr, style: Theme.of(context).textTheme.bodyMedium),
                  ],
                ),
                IconButton(
                  icon: const Icon(LucideIcons.bell),
                  onPressed: () => _push(NotificationCentreScreen(api: widget.api)),
                ),
              ],
            ),
            const SizedBox(height: 18),
            // Calm positivity card
            Container(
              padding: const EdgeInsets.all(18),
              decoration: BoxDecoration(
                color: DccColors.lightMint,
                borderRadius: BorderRadius.circular(14),
                border: Border.all(color: const Color(0xFFC6E0D7)),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Daily Dose of Positivity', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: DccColors.deepTeal)),
                  const SizedBox(height: 6),
                  Text('“$todayMsg”', style: Theme.of(context).textTheme.titleMedium),
                  const SizedBox(height: 10),
                  TextButton.icon(
                    onPressed: () => BedtimeAlarmService.speakReminder(todayMsg, lang),
                    icon: const Icon(LucideIcons.volume2, size: 18),
                    label: const Text('Read aloud'),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 16),
            // Progress & next reminder
            Row(
              children: [
                Expanded(
                  child: _infoCard('Hygiene today', '$done / $total done', LucideIcons.checkCircle2, () => setState(() => _tab = 1)),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: _infoCard('Bedtime alarm', remTime, LucideIcons.moon, () => setState(() => _tab = 2)),
                ),
              ],
            ),
            const SizedBox(height: 12),
            if (nextAppt != null)
              Card(
                child: ListTile(
                  leading: const Icon(LucideIcons.calendar, color: DccColors.deepTeal),
                  title: Text('${nextAppt['doctor_name']}'),
                  subtitle: Text('${nextAppt['appointment_date']} · ${nextAppt['slot_time']}'),
                  trailing: const Icon(LucideIcons.chevronRight),
                  onTap: () => _push(AppointmentsScreen(api: widget.api)),
                ),
              ),
            const SizedBox(height: 18),
            Text('Quick access', style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 10),
            GridView.count(
              crossAxisCount: 2,
              crossAxisSpacing: 12,
              mainAxisSpacing: 12,
              childAspectRatio: 1.55,
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              children: [
                _quickTile('My QR Code', LucideIcons.qrCode, () => _push(MyQrCodeScreen(api: widget.api, profile: _profile))),
                _quickTile('Find My Denture', LucideIcons.radio, () => _push(FindMyDentureScreen(api: widget.api))),
                _quickTile('Report Discomfort', LucideIcons.alertCircle, () => _push(DiscomfortReportScreen(api: widget.api, patientId: _profile!['id'] as String))),
                _quickTile('Caregiver Link', LucideIcons.users, () => _push(CaregiverConnectionScreen(api: widget.api, consentCode: _profile?['consent_code'] as String? ?? ''))),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Widget _infoCard(String label, String value, IconData icon, VoidCallback onTap) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(14),
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Icon(icon, color: DccColors.deepTeal, size: 22),
              const SizedBox(height: 10),
              Text(label, style: const TextStyle(fontSize: 12, color: DccColors.mutedGrey)),
              const SizedBox(height: 2),
              Text(value, style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: DccColors.charcoal)),
            ],
          ),
        ),
      ),
    );
  }

  Widget _quickTile(String title, IconData icon, VoidCallback onTap) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(14),
      child: Card(
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Icon(icon, color: DccColors.deepTeal, size: 26),
              const SizedBox(height: 8),
              Text(title, textAlign: TextAlign.center, style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13)),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildMoreHub() {
    final pid = _profile?['id'] as String? ?? '';
    final items = [
      ('My Profile', LucideIcons.user, () => _push(GenericListScreen(title: 'My Profile', api: widget.api, endpoint: '/patients/me', mode: 'profile'))),
      ('My Denture', LucideIcons.smile, () => _push(GenericListScreen(title: 'My Denture', api: widget.api, endpoint: '/patients/me/dentures', mode: 'list'))),
      ('Dental History', LucideIcons.history, () => _push(GenericListScreen(title: 'Dental History', api: widget.api, endpoint: '/patients/$pid/history', mode: 'list'))),
      ('My Doctor', LucideIcons.stethoscope, () => _push(GenericListScreen(title: 'Verified Doctors', api: widget.api, endpoint: '/doctors?verified_only=true', mode: 'list'))),
      ('Appointments', LucideIcons.calendar, () => _push(AppointmentsScreen(api: widget.api))),
      ('Daily Activity', LucideIcons.barChart2, () => _push(GenericListScreen(title: '14-Day Activity', api: widget.api, endpoint: '/patients/$pid/activity?days=14', mode: 'profile'))),
      ('Learning Centre', LucideIcons.bookOpen, () => _push(GenericListScreen(title: 'Learning Centre', api: widget.api, endpoint: '/education', mode: 'list'))),
      ('Find My Denture (RFID Demo)', LucideIcons.radio, () => _push(FindMyDentureScreen(api: widget.api))),
      ('My QR Code', LucideIcons.qrCode, () => _push(MyQrCodeScreen(api: widget.api, profile: _profile))),
      ('Caregiver Connection', LucideIcons.users, () => _push(CaregiverConnectionScreen(api: widget.api, consentCode: _profile?['consent_code'] as String? ?? ''))),
      ('Notification Centre', LucideIcons.bell, () => _push(NotificationCentreScreen(api: widget.api))),
      ('Settings & Memory Mode', LucideIcons.settings, () => _push(SettingsScreen(api: widget.api, largeMode: widget.largeMode, onToggleLargeMode: widget.onToggleLargeMode, onLogout: widget.onLogout))),
    ];
    return SafeArea(
      child: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          Text('Care Menu', style: Theme.of(context).textTheme.headlineMedium),
          const SizedBox(height: 14),
          ...items.map((it) => Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Card(
                  child: ListTile(
                    leading: Icon(it.$2, color: DccColors.deepTeal),
                    title: Text(it.$1, style: const TextStyle(fontWeight: FontWeight.w600)),
                    trailing: const Icon(LucideIcons.chevronRight, size: 18),
                    onTap: it.$3,
                  ),
                ),
              )),
        ],
      ),
    );
  }
}

/// 12. Hygiene Checklist
class HygieneChecklistScreen extends StatefulWidget {
  final ApiClient api;
  final VoidCallback onChanged;
  const HygieneChecklistScreen({super.key, required this.api, required this.onChanged});

  @override
  State<HygieneChecklistScreen> createState() => _HygieneChecklistScreenState();
}

class _HygieneChecklistScreenState extends State<HygieneChecklistScreen> {
  List<dynamic> _tasks = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final data = await widget.api.request('GET', '/tasks/today') as Map<String, dynamic>;
    if (mounted) {
      setState(() {
        _tasks = data['tasks'] as List<dynamic>;
        _loading = false;
      });
    }
  }

  Future<void> _mark(String id, String status) async {
    await widget.api.request('POST', '/tasks/$id/complete', body: {'status': status});
    await _load();
    widget.onChanged();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Hygiene Checklist')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : ListView.separated(
              padding: const EdgeInsets.all(20),
              itemCount: _tasks.length,
              separatorBuilder: (_, __) => const SizedBox(height: 12),
              itemBuilder: (_, idx) {
                final t = _tasks[idx] as Map<String, dynamic>;
                final done = t['status'] == 'completed';
                return Card(
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Expanded(child: Text(t['title'] as String, style: Theme.of(context).textTheme.titleMedium)),
                            Chip(
                              label: Text((t['status'] as String).replaceAll('_', ' ')),
                              backgroundColor: done ? DccColors.lightMint : DccColors.softCream,
                            ),
                          ],
                        ),
                        const SizedBox(height: 6),
                        Text(t['instructions'] as String, style: Theme.of(context).textTheme.bodyMedium),
                        const SizedBox(height: 12),
                        Row(
                          children: [
                            Expanded(
                              child: ElevatedButton(
                                onPressed: () => _mark(t['id'] as String, 'completed'),
                                child: const Text('Done'),
                              ),
                            ),
                            const SizedBox(width: 10),
                            OutlinedButton(
                              onPressed: () => _mark(t['id'] as String, 'skipped'),
                              child: const Text('Skip gently'),
                            ),
                          ],
                        ),
                      ],
                    ),
                  ),
                );
              },
            ),
    );
  }
}

/// 13. Bedtime Denture-Removal Alarm Settings
class SleepReminderSettingsScreen extends StatefulWidget {
  final ApiClient api;
  final VoidCallback onSaved;
  const SleepReminderSettingsScreen({super.key, required this.api, required this.onSaved});

  @override
  State<SleepReminderSettingsScreen> createState() => _SleepReminderSettingsScreenState();
}

class _SleepReminderSettingsScreenState extends State<SleepReminderSettingsScreen> {
  TimeOfDay _bedtime = const TimeOfDay(hour: 22, minute: 0);
  int _minutesBefore = 30;
  String _lang = 'en';
  bool _voice = true;
  String? _doctorOverride;
  String? _savedBanner;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final s = await widget.api.request('GET', '/sleep-schedule') as Map<String, dynamic>;
    final parts = (s['bedtime'] as String).split(':');
    if (mounted) {
      setState(() {
        _bedtime = TimeOfDay(hour: int.parse(parts[0]), minute: int.parse(parts[1]));
        _minutesBefore = s['reminder_minutes_before'] as int;
        _lang = s['voice_language'] as String;
        _voice = s['voice_enabled'] as bool;
        _doctorOverride = s['doctor_override_message'] as String?;
      });
    }
  }

  String _hhmm() => '${_bedtime.hour.toString().padLeft(2, '0')}:${_bedtime.minute.toString().padLeft(2, '0')}';

  Future<void> _save() async {
    final hhmm = _hhmm();
    await widget.api.request('PUT', '/sleep-schedule', body: {
      'bedtime': hhmm,
      'reminder_minutes_before': _minutesBefore,
      'voice_language': _lang,
      'voice_enabled': _voice,
    });
    await BedtimeAlarmService.scheduleDailyBedtimeAlarm(
      bedtimeHhmm: hhmm,
      minutesBefore: _minutesBefore,
      language: _lang,
      voiceEnabled: _voice,
      doctorOverrideMessage: _doctorOverride,
    );
    final trig = BedtimeAlarmService.calculateTriggerTime(hhmm, _minutesBefore);
    setState(() => _savedBanner = 'Native alarm rescheduled daily at ${trig.formatted}.');
    widget.onSaved();
  }

  @override
  Widget build(BuildContext context) {
    final trig = BedtimeAlarmService.calculateTriggerTime(_hhmm(), _minutesBefore);
    final msg = (_doctorOverride != null && _doctorOverride!.isNotEmpty)
        ? _doctorOverride!
        : DccStrings.bedtimeReminder(_lang);

    return Scaffold(
      appBar: AppBar(title: const Text('Bedtime Denture Alarm')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          Card(
            child: ListTile(
              leading: const Icon(LucideIcons.clock, color: DccColors.deepTeal),
              title: const Text('Your bedtime'),
              subtitle: Text('Alarm fires daily at ${trig.formatted}'),
              trailing: Text(_hhmm(), style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: DccColors.deepTeal)),
              onTap: () async {
                final picked = await showTimePicker(context: context, initialTime: _bedtime);
                if (picked != null) setState(() => _bedtime = picked);
              },
            ),
          ),
          const SizedBox(height: 16),
          const Text('Remind me before bedtime', style: TextStyle(fontWeight: FontWeight.w600)),
          const SizedBox(height: 8),
          SegmentedButton<int>(
            segments: const [
              ButtonSegment(value: 15, label: Text('15 min')),
              ButtonSegment(value: 30, label: Text('30 min')),
              ButtonSegment(value: 45, label: Text('45 min')),
            ],
            selected: {_minutesBefore},
            onSelectionChanged: (s) => setState(() => _minutesBefore = s.first),
          ),
          const SizedBox(height: 16),
          DropdownButtonFormField<String>(
            value: _lang,
            decoration: const InputDecoration(labelText: 'Voice reminder language'),
            items: const [
              DropdownMenuItem(value: 'en', child: Text('English')),
              DropdownMenuItem(value: 'hi', child: Text('हिन्दी (Hindi)')),
              DropdownMenuItem(value: 'mr', child: Text('मराठी (Marathi)')),
            ],
            onChanged: (v) => setState(() => _lang = v ?? 'en'),
          ),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('Speak reminder aloud (TTS)'),
            value: _voice,
            activeColor: DccColors.deepTeal,
            onChanged: (v) => setState(() => _voice = v),
          ),
          const SizedBox(height: 8),
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(color: DccColors.softCream, borderRadius: BorderRadius.circular(12)),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  _doctorOverride != null ? 'Dentist instruction (priority)' : 'Reminder message',
                  style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: DccColors.deepTeal),
                ),
                const SizedBox(height: 4),
                Text(msg),
                TextButton.icon(
                  onPressed: () => BedtimeAlarmService.speakReminder(msg, _lang),
                  icon: const Icon(LucideIcons.volume2, size: 18),
                  label: const Text('Preview voice'),
                ),
              ],
            ),
          ),
          const SizedBox(height: 18),
          ElevatedButton(onPressed: _save, child: const Text('Save & Schedule Alarm')),
          if (_savedBanner != null) ...[
            const SizedBox(height: 12),
            Text(_savedBanner!, style: const TextStyle(color: DccColors.deepTeal, fontWeight: FontWeight.w600)),
          ],
        ],
      ),
    );
  }
}

/// 17. Daily Dose of Positivity
class PositivityScreen extends StatefulWidget {
  final ApiClient api;
  const PositivityScreen({super.key, required this.api});

  @override
  State<PositivityScreen> createState() => _PositivityScreenState();
}

class _PositivityScreenState extends State<PositivityScreen> {
  Map<String, dynamic>? _today;
  String _lang = 'en';

  @override
  void initState() {
    super.initState();
    widget.api.request('GET', '/positivity/today').then((d) {
      if (mounted) setState(() => _today = d['today'] as Map<String, dynamic>?);
    });
  }

  @override
  Widget build(BuildContext context) {
    final text = _today == null
        ? 'Every new day is another chance to smile.'
        : (_today!['message_$_lang'] ?? _today!['message_en']) as String;
    return Scaffold(
      appBar: AppBar(title: const Text('Daily Dose of Positivity')),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Wrap(
              spacing: 8,
              children: ['en', 'hi', 'mr']
                  .map((l) => ChoiceChip(
                        label: Text(DccStrings.languageLabel(l)),
                        selected: _lang == l,
                        onSelected: (_) => setState(() => _lang = l),
                      ))
                  .toList(),
            ),
            const SizedBox(height: 24),
            Container(
              padding: const EdgeInsets.all(28),
              decoration: BoxDecoration(
                color: DccColors.lightMint,
                borderRadius: BorderRadius.circular(20),
                border: Border.all(color: const Color(0xFFC6E0D7)),
              ),
              child: Text('“$text”', textAlign: TextAlign.center, style: Theme.of(context).textTheme.headlineMedium),
            ),
            const SizedBox(height: 24),
            ElevatedButton.icon(
              onPressed: () => BedtimeAlarmService.speakReminder(text, _lang),
              icon: const Icon(LucideIcons.volume2),
              label: const Text('Listen aloud'),
            ),
            const SizedBox(height: 10),
            OutlinedButton.icon(
              style: OutlinedButton.styleFrom(minimumSize: const Size(double.infinity, 48)),
              onPressed: () => Share.share(text),
              icon: const Icon(LucideIcons.share2),
              label: const Text('Share reflection'),
            ),
          ],
        ),
      ),
    );
  }
}

/// 19. My QR Code (Opaque random token — zero medical data inside)
class MyQrCodeScreen extends StatefulWidget {
  final ApiClient api;
  final Map<String, dynamic>? profile;
  const MyQrCodeScreen({super.key, required this.api, required this.profile});

  @override
  State<MyQrCodeScreen> createState() => _MyQrCodeScreenState();
}

class _MyQrCodeScreenState extends State<MyQrCodeScreen> {
  String? _token;

  @override
  void initState() {
    super.initState();
    widget.api.request('GET', '/qr/my-token').then((res) {
      if (mounted) setState(() => _token = res['token'] as String?);
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('My Identification QR')),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            Text(widget.profile?['full_name'] as String? ?? '', style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: 16),
            if (_token != null)
              Container(
                padding: const EdgeInsets.all(20),
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(18),
                  border: Border.all(color: DccColors.warmBorder),
                ),
                child: QrImageView(data: _token!, size: 220, foregroundColor: DccColors.deepTeal),
              )
            else
              const Text('No active QR credential.'),
            const SizedBox(height: 16),
            const Text(
              'Zero medical records are stored inside this QR code. Only authenticated doctors can request authorized access.',
              textAlign: TextAlign.center,
              style: TextStyle(color: DccColors.mutedGrey),
            ),
            const SizedBox(height: 18),
            ElevatedButton(
              onPressed: () async {
                final res = await widget.api.request('POST', '/qr/generate', body: {});
                setState(() => _token = res['token'] as String?);
              },
              child: const Text('Regenerate Secure QR'),
            ),
          ],
        ),
      ),
    );
  }
}

/// 18. Find My Denture (Simulated Phase 1 RFID Proximity)
class FindMyDentureScreen extends StatelessWidget {
  final ApiClient api;
  const FindMyDentureScreen({super.key, required this.api});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Find My Denture')),
      body: FutureBuilder<dynamic>(
        future: api.request('GET', '/trackers'),
        builder: (context, snap) {
          if (!snap.hasData) return const Center(child: CircularProgressIndicator());
          final list = snap.data as List<dynamic>;
          return ListView(
            padding: const EdgeInsets.all(20),
            children: [
              Container(
                padding: const EdgeInsets.all(14),
                margin: const EdgeInsets.only(bottom: 14),
                decoration: BoxDecoration(color: DccColors.alertAmberBg, borderRadius: BorderRadius.circular(12)),
                child: const Text(
                  'SIMULATED PHASE 1 RFID DATA — Proximity-zone detection only (not GPS location).',
                  style: TextStyle(color: DccColors.alertAmberInk, fontWeight: FontWeight.w600),
                ),
              ),
              ...list.map((t) => Card(
                    margin: const EdgeInsets.only(bottom: 10),
                    child: ListTile(
                      leading: const Icon(LucideIcons.radio, color: DccColors.deepTeal),
                      title: Text('${t['label']}'),
                      subtitle: Text('Last zone: ${t['last_detected_location'] ?? 'Pending'}\nTag: ${t['tag_uid']}'),
                      isThreeLine: true,
                    ),
                  )),
            ],
          );
        },
      ),
    );
  }
}

/// 11. Appointments
class AppointmentsScreen extends StatelessWidget {
  final ApiClient api;
  const AppointmentsScreen({super.key, required this.api});

  @override
  Widget build(BuildContext context) => GenericListScreen(title: 'Appointments', api: api, endpoint: '/appointments', mode: 'list');
}

/// 15. Discomfort Reporting
class DiscomfortReportScreen extends StatefulWidget {
  final ApiClient api;
  final String patientId;
  const DiscomfortReportScreen({super.key, required this.api, required this.patientId});

  @override
  State<DiscomfortReportScreen> createState() => _DiscomfortReportScreenState();
}

class _DiscomfortReportScreenState extends State<DiscomfortReportScreen> {
  final _locCtrl = TextEditingController(text: 'Upper gum border');
  final _descCtrl = TextEditingController();
  double _severity = 2;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Report Discomfort')),
      body: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            TextField(controller: _locCtrl, decoration: const InputDecoration(labelText: 'Location')),
            const SizedBox(height: 14),
            Text('Discomfort level: ${_severity.round()} / 5'),
            Slider(value: _severity, min: 1, max: 5, divisions: 4, activeColor: DccColors.deepTeal, onChanged: (v) => setState(() => _severity = v)),
            TextField(controller: _descCtrl, maxLines: 4, decoration: const InputDecoration(labelText: 'Describe sensation')),
            const SizedBox(height: 18),
            ElevatedButton(
              onPressed: () async {
                await widget.api.request('POST', '/patients/${widget.patientId}/discomfort', body: {
                  'location': _locCtrl.text.trim(),
                  'symptom_type': 'soreness',
                  'severity': _severity.round(),
                  'description': _descCtrl.text.trim(),
                });
                if (context.mounted) Navigator.pop(context);
              },
              child: const Text('Send to Dentist'),
            ),
          ],
        ),
      ),
    );
  }
}

/// 20. Caregiver Connection
class CaregiverConnectionScreen extends StatelessWidget {
  final ApiClient api;
  final String consentCode;
  const CaregiverConnectionScreen({super.key, required this.api, required this.consentCode});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Caregiver Connection')),
      body: Padding(
        padding: const EdgeInsets.all(20),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              width: double.infinity,
              padding: const EdgeInsets.all(18),
              decoration: BoxDecoration(color: DccColors.lightMint, borderRadius: BorderRadius.circular(14)),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Your Care Consent Code', style: TextStyle(fontSize: 12, color: DccColors.deepTeal, fontWeight: FontWeight.w600)),
                  const SizedBox(height: 4),
                  Text(consentCode, style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w700, letterSpacing: 1.5)),
                ],
              ),
            ),
            const SizedBox(height: 16),
            const Text('Share this code only with trusted family members or legally authorized caregivers.'),
          ],
        ),
      ),
    );
  }
}

/// 21. Notification Centre
class NotificationCentreScreen extends StatelessWidget {
  final ApiClient api;
  const NotificationCentreScreen({super.key, required this.api});

  @override
  Widget build(BuildContext context) => GenericListScreen(title: 'Notification Centre', api: api, endpoint: '/notifications', mode: 'list');
}

/// 22. Settings & Alzheimer's-friendly simplified mode
class SettingsScreen extends StatelessWidget {
  final ApiClient api;
  final bool largeMode;
  final ValueChanged<bool> onToggleLargeMode;
  final VoidCallback onLogout;
  const SettingsScreen({
    super.key,
    required this.api,
    required this.largeMode,
    required this.onToggleLargeMode,
    required this.onLogout,
  });

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Settings')),
      body: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          SwitchListTile(
            title: const Text('Simplified Memory-Support Mode'),
            subtitle: const Text('Enlarges text, buttons, and touch targets for calm navigation'),
            activeColor: DccColors.deepTeal,
            value: largeMode,
            onChanged: onToggleLargeMode,
          ),
          const Divider(height: 32),
          OutlinedButton.icon(
            style: OutlinedButton.styleFrom(minimumSize: const Size(double.infinity, 50)),
            onPressed: () async {
              try {
                await api.request('POST', '/auth/logout', body: {});
              } catch (_) {}
              await api.clearTokens();
              onLogout();
            },
            icon: const Icon(LucideIcons.logOut),
            label: const Text('Sign out'),
          ),
        ],
      ),
    );
  }
}

class GenericListScreen extends StatelessWidget {
  final String title;
  final ApiClient api;
  final String endpoint;
  final String mode;
  const GenericListScreen({super.key, required this.title, required this.api, required this.endpoint, required this.mode});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: FutureBuilder<dynamic>(
        future: api.request('GET', endpoint),
        builder: (context, snap) {
          if (snap.hasError) return Center(child: Text('${snap.error}'));
          if (!snap.hasData) return const Center(child: CircularProgressIndicator());
          if (mode == 'profile' && snap.data is Map) {
            final map = snap.data as Map<String, dynamic>;
            return ListView(
              padding: const EdgeInsets.all(20),
              children: map.entries
                  .where((e) => e.value != null && e.value is! List && e.value is! Map)
                  .map((e) => Card(
                        margin: const EdgeInsets.only(bottom: 8),
                        child: ListTile(title: Text(e.key.replaceAll('_', ' ')), subtitle: Text('${e.value}')),
                      ))
                  .toList(),
            );
          }
          final list = snap.data is List ? snap.data as List<dynamic> : [];
          return ListView.separated(
            padding: const EdgeInsets.all(20),
            itemCount: list.length,
            separatorBuilder: (_, __) => const SizedBox(height: 10),
            itemBuilder: (_, i) {
              final item = list[i] as Map<String, dynamic>;
              return Card(
                child: ListTile(
                  title: Text('${item['title'] ?? item['label'] ?? item['full_name'] ?? item['reason'] ?? 'Record'}'),
                  subtitle: Text('${item['description'] ?? item['summary'] ?? item['body'] ?? item['clinic_name'] ?? item['status'] ?? ''}'),
                ),
              );
            },
          );
        },
      ),
    );
  }
}
