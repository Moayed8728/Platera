import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/session/session.dart';
import '../../../core/theme/app_theme.dart';
import '../data/auth_api.dart';
import 'auth_widgets.dart';

/// Lets the signed-in user change their own password. Opened with
/// [ChangePasswordScreen.open] so it needs no shared route; any role's home
/// can link to it. Java revokes every session on success, so the user signs in
/// again. Role, status and approval are never editable here.
class ChangePasswordScreen extends ConsumerStatefulWidget {
  const ChangePasswordScreen({super.key});

  static const minLength = 10;
  static const maxBytes = 72;

  static Future<void> open(BuildContext context) {
    return Navigator.of(context).push(
      MaterialPageRoute<void>(builder: (_) => const ChangePasswordScreen()),
    );
  }

  @override
  ConsumerState<ChangePasswordScreen> createState() =>
      _ChangePasswordScreenState();
}

class _ChangePasswordScreenState extends ConsumerState<ChangePasswordScreen> {
  final _form = GlobalKey<FormState>();
  final _current = TextEditingController();
  final _next = TextEditingController();
  final _confirm = TextEditingController();
  bool _busy = false;
  String? _error;
  String? _currentError;
  String? _nextError;

  @override
  void dispose() {
    _current.dispose();
    _next.dispose();
    _confirm.dispose();
    super.dispose();
  }

  String? _validateNew(String? value) {
    final password = value ?? '';
    if (password.length < ChangePasswordScreen.minLength) {
      return 'Use at least ${ChangePasswordScreen.minLength} characters.';
    }
    if (utf8.encode(password).length > ChangePasswordScreen.maxBytes) {
      return 'This password is too long.';
    }
    return null;
  }

  Future<void> _submit() async {
    setState(() {
      _error = null;
      _currentError = null;
      _nextError = null;
    });
    if (!_form.currentState!.validate()) return;
    setState(() => _busy = true);
    try {
      await ref.read(authApiProvider).changePassword(_current.text, _next.text);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Password changed. Sign in with your new password.'),
        ),
      );
      final session = ref.read(sessionProvider.notifier);
      Navigator.of(context).pop();
      await session.signOut();
    } on AuthFailure catch (failure) {
      if (!mounted) return;
      setState(() {
        switch (failure.code) {
          case 'CURRENT_PASSWORD_INCORRECT':
            _currentError = 'Your current password is incorrect.';
          case 'PASSWORD_UNCHANGED':
            _nextError = 'Choose a password different from the current one.';
          case 'PASSWORD_TOO_LONG':
            _nextError = 'This password is too long.';
          case 'TOO_MANY_ATTEMPTS':
            _error = 'Too many attempts. Try again later.';
          case 'NETWORK':
            _error = 'Can\'t reach PLATERA. Check your connection.';
          default:
            _error = 'Something went wrong. Please try again.';
        }
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Change password')),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(AppSpacing.large),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: Form(
                key: _form,
                child: AutofillGroup(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      if (_error != null) ...[
                        FormErrorBanner(message: _error!),
                        const SizedBox(height: AppSpacing.medium),
                      ],
                      PasswordField(
                        controller: _current,
                        label: 'Current password',
                        errorText: _currentError,
                        validator: (value) => (value ?? '').isEmpty
                            ? 'Enter your current password.'
                            : null,
                      ),
                      const SizedBox(height: AppSpacing.medium),
                      PasswordField(
                        controller: _next,
                        label: 'New password',
                        errorText: _nextError,
                        autofillHints: const [AutofillHints.newPassword],
                        validator: _validateNew,
                      ),
                      const SizedBox(height: AppSpacing.medium),
                      PasswordField(
                        controller: _confirm,
                        label: 'Confirm new password',
                        autofillHints: const [AutofillHints.newPassword],
                        textInputAction: TextInputAction.done,
                        onSubmitted: (_) => _submit(),
                        validator: (value) => value == _next.text
                            ? null
                            : 'Passwords do not match.',
                      ),
                      const SizedBox(height: AppSpacing.medium),
                      const Text('You will be signed out on all your devices.'),
                      const SizedBox(height: AppSpacing.large),
                      BusyButton(
                        label: 'Change password',
                        busy: _busy,
                        onPressed: _submit,
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
