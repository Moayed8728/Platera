import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/session/session.dart';
import '../../../core/theme/app_theme.dart';
import '../administration_routes.dart';
import '../data/auth_api.dart';
import 'auth_widgets.dart';

class CreateAccountScreen extends ConsumerStatefulWidget {
  const CreateAccountScreen({super.key});

  @override
  ConsumerState<CreateAccountScreen> createState() =>
      _CreateAccountScreenState();
}

class _CreateAccountScreenState extends ConsumerState<CreateAccountScreen> {
  static const minLength = 10;
  static const maxBytes = 72;

  final _form = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _confirm = TextEditingController();
  bool _busy = false;
  bool _storeOwner = false;
  String? _error;
  String? _emailError;
  String? _passwordError;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    _confirm.dispose();
    super.dispose();
  }

  String? _validatePassword(String? value) {
    final password = value ?? '';
    if (password.length < minLength) {
      return 'Use at least $minLength characters.';
    }
    if (utf8.encode(password).length > maxBytes) {
      return 'This password is too long.';
    }
    return null;
  }

  Future<void> _submit() async {
    setState(() {
      _error = null;
      _emailError = null;
      _passwordError = null;
    });
    if (!_form.currentState!.validate()) return;
    setState(() => _busy = true);
    final email = _email.text.trim();
    final api = ref.read(authApiProvider);
    try {
      await api.register(email, _password.text, storeOwner: _storeOwner);
      final signedIn = await api.signIn(email, _password.text);
      await ref
          .read(sessionProvider.notifier)
          .signIn(signedIn.accessToken, signedIn.profile);
    } on AuthFailure catch (failure) {
      if (!mounted) return;
      setState(() {
        switch (failure.code) {
          case 'EMAIL_UNAVAILABLE':
            _emailError = 'An account with this email already exists.';
          case 'PASSWORD_TOO_LONG':
            _passwordError = 'This password is too long.';
          case 'VALIDATION_FAILED':
            if (failure.fields.contains('email')) {
              _emailError = 'Enter a valid email address.';
            }
            if (failure.fields.contains('password')) {
              _passwordError = 'Use $minLength to 72 characters.';
            }
          case 'NETWORK':
            _error = 'Can\'t reach PLATERA. Check your connection.';
          default:
            _error = 'Something went wrong. Please try again.';
        }
      });
    } on FormatException {
      if (mounted) {
        setState(() => _error = 'Something went wrong. Please try again.');
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return AuthScaffold(
      onBack: _busy ? null : () => context.go(AdministrationPaths.signIn),
      children: [
        Text('Create your account', style: text.headlineMedium),
        const SizedBox(height: 4),
        Text(
          'Start saving on surplus food in under a minute.',
          style: text.bodyLarge,
        ),
        const SizedBox(height: AppSpacing.large),
        if (_error != null) ...[
          FormErrorBanner(message: _error!),
          const SizedBox(height: AppSpacing.medium),
        ],
        Form(
          key: _form,
          child: AutofillGroup(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                SegmentedButton<bool>(
                  segments: const [
                    ButtonSegment(
                      value: false,
                      label: Text('I want to buy'),
                      icon: Icon(Icons.shopping_bag_outlined),
                    ),
                    ButtonSegment(
                      value: true,
                      label: Text('I run a store'),
                      icon: Icon(Icons.storefront_outlined),
                    ),
                  ],
                  selected: {_storeOwner},
                  showSelectedIcon: false,
                  onSelectionChanged: _busy
                      ? null
                      : (choice) => setState(() => _storeOwner = choice.first),
                ),
                if (_storeOwner) ...[
                  const SizedBox(height: AppSpacing.small),
                  Text(
                    'Store accounts are checked by the PLATERA team before '
                    'you can list food.',
                    style: text.bodySmall,
                  ),
                ],
                const SizedBox(height: AppSpacing.medium),
                TextFormField(
                  controller: _email,
                  keyboardType: TextInputType.emailAddress,
                  textInputAction: TextInputAction.next,
                  autofillHints: const [AutofillHints.email],
                  autocorrect: false,
                  validator: validateEmail,
                  decoration: InputDecoration(
                    labelText: 'Email',
                    prefixIcon: const Icon(Icons.mail_outline),
                    errorText: _emailError,
                  ),
                ),
                const SizedBox(height: AppSpacing.medium),
                PasswordField(
                  controller: _password,
                  label: 'Password',
                  autofillHints: const [AutofillHints.newPassword],
                  validator: _validatePassword,
                  errorText: _passwordError,
                  onChanged: (_) => setState(() {}),
                ),
                const SizedBox(height: AppSpacing.small),
                PasswordStrength(password: _password.text),
                const SizedBox(height: AppSpacing.medium),
                PasswordField(
                  controller: _confirm,
                  label: 'Confirm password',
                  autofillHints: const [AutofillHints.newPassword],
                  textInputAction: TextInputAction.done,
                  onSubmitted: (_) => _submit(),
                  validator: (value) => value == _password.text
                      ? null
                      : 'Passwords don\'t match.',
                ),
                const SizedBox(height: AppSpacing.large),
                BusyButton(
                  label: 'Create account',
                  busy: _busy,
                  onPressed: _submit,
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: AppSpacing.large),
        Wrap(
          alignment: WrapAlignment.center,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            Text('Already have an account?', style: text.bodyMedium),
            TextButton(
              onPressed: _busy
                  ? null
                  : () => context.go(AdministrationPaths.signIn),
              child: const Text('Sign in'),
            ),
          ],
        ),
      ],
    );
  }
}

/// Coloured bar rating the password. Advisory only; Java enforces the rules.
class PasswordStrength extends StatelessWidget {
  const PasswordStrength({required this.password, super.key});
  final String password;

  @override
  Widget build(BuildContext context) {
    final (value, color, label) = _rate(password);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        ClipRRect(
          borderRadius: BorderRadius.circular(4),
          child: LinearProgressIndicator(
            value: value,
            minHeight: 6,
            color: color,
            backgroundColor: Theme.of(context)
                .colorScheme
                .surfaceContainerHighest,
            semanticsLabel: 'Password strength',
          ),
        ),
        const SizedBox(height: 4),
        Text(label, style: Theme.of(context).textTheme.bodySmall),
      ],
    );
  }

  static (double, Color, String) _rate(String password) {
    if (password.isEmpty) return (0, Colors.grey, 'Use 10 to 72 characters.');
    if (password.length < 10) return (.2, Colors.red, 'Too short');
    var score = 0;
    if (password.length >= 14) score++;
    if (RegExp('[A-Z]').hasMatch(password) &&
        RegExp('[a-z]').hasMatch(password)) {
      score++;
    }
    if (RegExp(r'\d').hasMatch(password)) score++;
    if (RegExp(r'[^A-Za-z0-9]').hasMatch(password)) score++;
    return switch (score) {
      0 => (.4, Colors.orange, 'Okay'),
      1 => (.6, Colors.amber.shade700, 'Good'),
      2 || 3 => (.8, Colors.green, 'Strong'),
      _ => (1, Colors.green.shade800, 'Very strong'),
    };
  }
}
