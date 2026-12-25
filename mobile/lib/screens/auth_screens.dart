import 'package:flutter/material.dart';
import 'package:lucide_icons/lucide_icons.dart';

import '../services/api_client.dart';
import '../theme.dart';

/// 1. Splash Screen
class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: DccColors.warmWhite,
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Container(
                width: 72,
                height: 72,
                decoration: BoxDecoration(
                  color: DccColors.deepTeal,
                  borderRadius: BorderRadius.circular(18),
                ),
                child: const Icon(LucideIcons.smile, color: Colors.white, size: 38),
              ),
              const SizedBox(height: 20),
              Text('Denture Care Connect', style: Theme.of(context).textTheme.headlineMedium),
              const SizedBox(height: 8),
              Text(
                'Care for your smile. Support for your journey.',
                textAlign: TextAlign.center,
                style: Theme.of(context).textTheme.bodyMedium,
              ),
              const SizedBox(height: 28),
              const SizedBox(
                width: 28,
                height: 28,
                child: CircularProgressIndicator(color: DccColors.deepTeal, strokeWidth: 2.5),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// 2. Onboarding Screen
class OnboardingScreen extends StatefulWidget {
  final VoidCallback onComplete;
  const OnboardingScreen({super.key, required this.onComplete});

  @override
  State<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends State<OnboardingScreen> {
  final PageController _controller = PageController();
  int _page = 0;

  static const _slides = [
    (
      icon: LucideIcons.moon,
      title: 'Gentle Bedtime Reminders',
      body: 'Choose your sleeping time and receive calm voice reminders 15, 30, or 45 minutes before bed—even when the app is closed.',
    ),
    (
      icon: LucideIcons.qrCode,
      title: 'Safe QR Identification',
      body: 'Carry an opaque identification QR code for authorized dentist visits. Zero medical records are stored inside the code itself.',
    ),
    (
      icon: LucideIcons.heartHandshake,
      title: 'Support for Families & Memory Care',
      body: 'Optional simplified mode with larger buttons, Marathi/Hindi/English voice prompts, and gentle caregiver check-ins.',
    ),
  ];

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            children: [
              Align(
                alignment: Alignment.centerRight,
                child: TextButton(onPressed: widget.onComplete, child: const Text('Skip')),
              ),
              Expanded(
                child: PageView.builder(
                  controller: _controller,
                  onPageChanged: (i) => setState(() => _page = i),
                  itemCount: _slides.length,
                  itemBuilder: (_, idx) {
                    final s = _slides[idx];
                    return Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Container(
                          width: 88,
                          height: 88,
                          decoration: BoxDecoration(
                            color: DccColors.lightMint,
                            borderRadius: BorderRadius.circular(22),
                          ),
                          child: Icon(s.icon, size: 42, color: DccColors.deepTeal),
                        ),
                        const SizedBox(height: 28),
                        Text(s.title, textAlign: TextAlign.center, style: Theme.of(context).textTheme.headlineMedium),
                        const SizedBox(height: 12),
                        Text(s.body, textAlign: TextAlign.center, style: Theme.of(context).textTheme.bodyLarge?.copyWith(color: DccColors.mutedGrey)),
                      ],
                    );
                  },
                ),
              ),
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: List.generate(
                  _slides.length,
                  (i) => Container(
                    margin: const EdgeInsets.symmetric(horizontal: 4, vertical: 16),
                    width: i == _page ? 24 : 8,
                    height: 8,
                    decoration: BoxDecoration(
                      color: i == _page ? DccColors.deepTeal : DccColors.warmBorder,
                      borderRadius: BorderRadius.circular(4),
                    ),
                  ),
                ),
              ),
              ElevatedButton(
                onPressed: () {
                  if (_page < _slides.length - 1) {
                    _controller.nextPage(duration: const Duration(milliseconds: 260), curve: Curves.easeOut);
                  } else {
                    widget.onComplete();
                  }
                },
                child: Text(_page < _slides.length - 1 ? 'Continue' : 'Get Started'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// 3. Login Screen
class LoginScreen extends StatefulWidget {
  final ApiClient api;
  final VoidCallback onAuthenticated;
  final VoidCallback onOpenRegister;
  final VoidCallback onOpenForgot;

  const LoginScreen({
    super.key,
    required this.api,
    required this.onAuthenticated,
    required this.onOpenRegister,
    required this.onOpenForgot,
  });

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _emailCtrl = TextEditingController();
  final _pwCtrl = TextEditingController();
  bool _loading = false;
  String? _error;

  Future<void> _submit() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final data = await widget.api.request('POST', '/auth/login', body: {
        'email': _emailCtrl.text.trim(),
        'password': _pwCtrl.text,
      }) as Map<String, dynamic>;
      await widget.api.saveTokens(data['access_token'] as String, data['refresh_token'] as String);
      widget.onAuthenticated();
    } catch (e) {
      setState(() => _error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const SizedBox(height: 24),
              Text('Welcome back', style: Theme.of(context).textTheme.headlineMedium),
              const SizedBox(height: 6),
              Text('Sign in to care for your smile and daily routine.', style: Theme.of(context).textTheme.bodyMedium),
              const SizedBox(height: 28),
              if (_error != null)
                Container(
                  width: double.infinity,
                  margin: const EdgeInsets.only(bottom: 16),
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: const Color(0xFFFCEEEC),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Text(_error!, style: const TextStyle(color: Color(0xFF7D2B22))),
                ),
              const Text('Email address', style: TextStyle(fontWeight: FontWeight.w600)),
              const SizedBox(height: 6),
              TextField(controller: _emailCtrl, keyboardType: TextInputType.emailAddress),
              const SizedBox(height: 16),
              const Text('Password', style: TextStyle(fontWeight: FontWeight.w600)),
              const SizedBox(height: 6),
              TextField(controller: _pwCtrl, obscureText: true),
              Align(
                alignment: Alignment.centerRight,
                child: TextButton(onPressed: widget.onOpenForgot, child: const Text('Forgot password?')),
              ),
              const SizedBox(height: 8),
              ElevatedButton(
                onPressed: _loading ? null : _submit,
                child: Text(_loading ? 'Signing in…' : 'Sign in'),
              ),
              const SizedBox(height: 16),
              OutlinedButton(
                style: OutlinedButton.styleFrom(minimumSize: const Size(double.infinity, 52)),
                onPressed: widget.onOpenRegister,
                child: const Text('Create patient account'),
              ),
              const SizedBox(height: 24),
              TextButton(
                onPressed: () {
                  _emailCtrl.text = 'ramesh@denturecare.demo';
                  _pwCtrl.text = 'DemoCare#2026';
                },
                child: const Text('Fill sample demo patient (Ramesh Deshmukh)'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

/// 4. Patient Registration Screen
class RegisterScreen extends StatefulWidget {
  final ApiClient api;
  final VoidCallback onAuthenticated;
  final VoidCallback onBack;

  const RegisterScreen({super.key, required this.api, required this.onAuthenticated, required this.onBack});

  @override
  State<RegisterScreen> createState() => _RegisterScreenState();
}

class _RegisterScreenState extends State<RegisterScreen> {
  final _nameCtrl = TextEditingController();
  final _emailCtrl = TextEditingController();
  final _phoneCtrl = TextEditingController();
  final _pwCtrl = TextEditingController();
  String _lang = 'en';
  bool _alzMode = false;
  bool _loading = false;
  String? _error;

  Future<void> _submit() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final data = await widget.api.request('POST', '/auth/register', body: {
        'full_name': _nameCtrl.text.trim(),
        'email': _emailCtrl.text.trim(),
        'phone': _phoneCtrl.text.trim(),
        'password': _pwCtrl.text,
        'role': 'patient',
        'preferred_language': _lang,
        'alzheimers_flag': _alzMode,
      }) as Map<String, dynamic>;
      await widget.api.saveTokens(data['access_token'] as String, data['refresh_token'] as String);
      widget.onAuthenticated();
    } catch (e) {
      setState(() => _error = e.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Create patient account'), leading: BackButton(onPressed: widget.onBack)),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (_error != null) Text(_error!, style: const TextStyle(color: Color(0xFF7D2B22))),
            const Text('Full name'),
            const SizedBox(height: 6),
            TextField(controller: _nameCtrl),
            const SizedBox(height: 14),
            const Text('Email address'),
            const SizedBox(height: 6),
            TextField(controller: _emailCtrl, keyboardType: TextInputType.emailAddress),
            const SizedBox(height: 14),
            const Text('Phone number'),
            const SizedBox(height: 6),
            TextField(controller: _phoneCtrl, keyboardType: TextInputType.phone),
            const SizedBox(height: 14),
            const Text('Password (8+ characters)'),
            const SizedBox(height: 6),
            TextField(controller: _pwCtrl, obscureText: true),
            const SizedBox(height: 14),
            const Text('Preferred voice language'),
            const SizedBox(height: 6),
            DropdownButtonFormField<String>(
              value: _lang,
              items: const [
                DropdownMenuItem(value: 'en', child: Text('English')),
                DropdownMenuItem(value: 'hi', child: Text('हिन्दी (Hindi)')),
                DropdownMenuItem(value: 'mr', child: Text('मराठी (Marathi)')),
              ],
              onChanged: (v) => setState(() => _lang = v ?? 'en'),
            ),
            const SizedBox(height: 12),
            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              activeColor: DccColors.deepTeal,
              title: const Text('Simplified memory-support mode'),
              subtitle: const Text('Larger buttons, extra clear labels, calm pacing'),
              value: _alzMode,
              onChanged: (v) => setState(() => _alzMode = v),
            ),
            const SizedBox(height: 18),
            ElevatedButton(
              onPressed: _loading ? null : _submit,
              child: Text(_loading ? 'Creating account…' : 'Create Account'),
            ),
          ],
        ),
      ),
    );
  }
}

/// 5. Forgot Password Screen
class ForgotPasswordScreen extends StatefulWidget {
  final ApiClient api;
  final VoidCallback onBack;
  const ForgotPasswordScreen({super.key, required this.api, required this.onBack});

  @override
  State<ForgotPasswordScreen> createState() => _ForgotPasswordScreenState();
}

class _ForgotPasswordScreenState extends State<ForgotPasswordScreen> {
  final _emailCtrl = TextEditingController();
  String? _status;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Reset password'), leading: BackButton(onPressed: widget.onBack)),
      body: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Enter your registered email to request a reset link.', style: Theme.of(context).textTheme.bodyLarge),
            const SizedBox(height: 16),
            TextField(controller: _emailCtrl, keyboardType: TextInputType.emailAddress),
            const SizedBox(height: 16),
            ElevatedButton(
              onPressed: () async {
                final res = await widget.api.request('POST', '/auth/forgot-password', body: {'email': _emailCtrl.text.trim()});
                setState(() => _status = res['message'] as String);
              },
              child: const Text('Request Reset Link'),
            ),
            if (_status != null) ...[const SizedBox(height: 16), Text(_status!, style: const TextStyle(color: DccColors.deepTeal))],
          ],
        ),
      ),
    );
  }
}
