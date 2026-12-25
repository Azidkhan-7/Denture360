import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'screens/auth_screens.dart';
import 'screens/patient_screens.dart';
import 'services/api_client.dart';
import 'services/bedtime_alarm_service.dart';
import 'theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  try {
    await BedtimeAlarmService.initialize();
  } catch (_) {
    // Gracefully skip Android-only alarm initialization when running widget tests or iOS simulator
  }
  runApp(const DentureCareConnectApp());
}

enum _AuthStage { splash, onboarding, login, register, forgot, home }

class DentureCareConnectApp extends StatefulWidget {
  const DentureCareConnectApp({super.key});

  @override
  State<DentureCareConnectApp> createState() => _DentureCareConnectAppState();
}

class _DentureCareConnectAppState extends State<DentureCareConnectApp> {
  final ApiClient _api = ApiClient();
  _AuthStage _stage = _AuthStage.splash;
  bool _largeMode = false;

  @override
  void initState() {
    super.initState();
    _bootstrap();
  }

  Future<void> _bootstrap() async {
    final prefs = await SharedPreferences.getInstance();
    _largeMode = prefs.getBool('dcc_large_mode') ?? false;
    final token = await _api.getAccessToken();
    final onboarded = prefs.getBool('dcc_onboarded') ?? false;

    if (token != null) {
      try {
        await _api.request('GET', '/auth/me');
        if (mounted) setState(() => _stage = _AuthStage.home);
        return;
      } catch (_) {
        await _api.clearTokens();
      }
    }
    if (mounted) {
      setState(() => _stage = onboarded ? _AuthStage.login : _AuthStage.onboarding);
    }
  }

  @override
  Widget build(BuildContext context) {
    Widget body;
    switch (_stage) {
      case _AuthStage.splash:
        body = const SplashScreen();
        break;
      case _AuthStage.onboarding:
        body = OnboardingScreen(onComplete: () async {
          final prefs = await SharedPreferences.getInstance();
          await prefs.setBool('dcc_onboarded', true);
          setState(() => _stage = _AuthStage.login);
        });
        break;
      case _AuthStage.login:
        body = LoginScreen(
          api: _api,
          onAuthenticated: () => setState(() => _stage = _AuthStage.home),
          onOpenRegister: () => setState(() => _stage = _AuthStage.register),
          onOpenForgot: () => setState(() => _stage = _AuthStage.forgot),
        );
        break;
      case _AuthStage.register:
        body = RegisterScreen(
          api: _api,
          onAuthenticated: () => setState(() => _stage = _AuthStage.home),
          onBack: () => setState(() => _stage = _AuthStage.login),
        );
        break;
      case _AuthStage.forgot:
        body = ForgotPasswordScreen(
          api: _api,
          onBack: () => setState(() => _stage = _AuthStage.login),
        );
        break;
      case _AuthStage.home:
        body = PatientHomeShell(
          api: _api,
          largeMode: _largeMode,
          onToggleLargeMode: (val) async {
            final prefs = await SharedPreferences.getInstance();
            await prefs.setBool('dcc_large_mode', val);
            setState(() => _largeMode = val);
          },
          onLogout: () => setState(() => _stage = _AuthStage.login),
        );
        break;
    }

    return MaterialApp(
      title: 'Denture Care Connect',
      debugShowCheckedModeBanner: false,
      theme: buildDccTheme(largeMode: _largeMode),
      home: body,
    );
  }
}
