import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/session/session.dart';
import '../../../core/theme/app_theme.dart';
import '../administration_routes.dart';
import '../data/auth_api.dart';
import 'auth_widgets.dart';

class SignInScreen extends ConsumerStatefulWidget {
  const SignInScreen({super.key});

  @override
  ConsumerState<SignInScreen> createState() => _SignInScreenState();
}

class _SignInScreenState extends ConsumerState<SignInScreen> {
  final _form = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    setState(() => _error = null);
    if (!_form.currentState!.validate()) return;
    setState(() => _busy = true);
    try {
      final signedIn = await ref
          .read(authApiProvider)
          .signIn(_email.text.trim(), _password.text);
      await ref
          .read(sessionProvider.notifier)
          .signIn(signedIn.accessToken, signedIn.profile);
    } on AuthFailure catch (failure) {
      if (!mounted) return;
      setState(
        () => _error = switch (failure.code) {
          'INVALID_CREDENTIALS' ||
          'VALIDATION_FAILED' => 'Email or password is incorrect.',
          'ACCOUNT_DISABLED' => 'This account has been disabled.',
          'TOO_MANY_ATTEMPTS' =>
            'Too many sign-in attempts. Wait a few minutes and try again.',
          'NETWORK' => 'Can\'t reach PLATERA. Check your connection.',
          _ => 'Something went wrong. Please try again.',
        },
      );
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
      children: [
        const BrandHeader(),
        const SizedBox(height: 32),
        Text('Welcome back', style: text.headlineMedium),
        const SizedBox(height: 4),
        Text('Sign in to continue.', style: text.bodyLarge),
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
                TextFormField(
                  controller: _email,
                  keyboardType: TextInputType.emailAddress,
                  textInputAction: TextInputAction.next,
                  autofillHints: const [AutofillHints.email],
                  autocorrect: false,
                  validator: validateEmail,
                  decoration: const InputDecoration(
                    labelText: 'Email',
                    prefixIcon: Icon(Icons.mail_outline),
                  ),
                ),
                const SizedBox(height: AppSpacing.medium),
                PasswordField(
                  controller: _password,
                  label: 'Password',
                  textInputAction: TextInputAction.done,
                  onSubmitted: (_) => _submit(),
                  validator: (value) =>
                      (value ?? '').isEmpty ? 'Enter your password.' : null,
                ),
                const SizedBox(height: AppSpacing.large),
                BusyButton(label: 'Sign in', busy: _busy, onPressed: _submit),
              ],
            ),
          ),
        ),
        const SizedBox(height: 28),
        Row(
          children: [
            const Expanded(child: Divider()),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              child: Text('New to PLATERA?', style: text.bodySmall),
            ),
            const Expanded(child: Divider()),
          ],
        ),
        const SizedBox(height: AppSpacing.medium),
        OutlinedButton(
          onPressed: _busy
              ? null
              : () => context.go(AdministrationPaths.createAccount),
          style: OutlinedButton.styleFrom(
            minimumSize: const Size.fromHeight(52),
          ),
          child: const Text('Create account'),
        ),
        const SizedBox(height: AppSpacing.small),
        TextButton(
          onPressed: () => context.go(AdministrationPaths.connection),
          child: const Text('Check service connection'),
        ),
      ],
    );
  }
}
