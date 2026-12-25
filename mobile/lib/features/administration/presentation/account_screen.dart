import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/session/session.dart';
import '../../../core/theme/app_theme.dart';
import '../data/auth_api.dart';
import 'auth_widgets.dart';
import 'change_password_screen.dart';

/// The signed-in user's own account: display name and password. Opened with
/// [AccountScreen.open] so it needs no shared route; any role's home can link
/// to it. Email, role and approval are shown by Java and never editable here.
class AccountScreen extends ConsumerStatefulWidget {
  const AccountScreen({super.key});

  static const maxNameLength = 80;

  static Future<void> open(BuildContext context) =>
      Navigator.of(context)
          .push(MaterialPageRoute<void>(builder: (_) => const AccountScreen()));

  @override
  ConsumerState<AccountScreen> createState() => _AccountScreenState();
}

class _AccountScreenState extends ConsumerState<AccountScreen> {
  final _form = GlobalKey<FormState>();
  late final _name = TextEditingController(
    text: ref.read(sessionProvider).profile?.displayName,
  );
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    setState(() => _error = null);
    if (!_form.currentState!.validate()) return;
    setState(() => _busy = true);
    final name = _name.text.trim();
    try {
      final profile = await ref
          .read(authApiProvider)
          .updateDisplayName(name.isEmpty ? null : name);
      if (!mounted) return;
      ref.read(sessionProvider.notifier).profileChanged(profile);
      _name.text = profile.displayName ?? '';
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Name saved')));
    } on AuthFailure catch (failure) {
      if (!mounted) return;
      setState(() {
        _error = switch (failure.code) {
          'NETWORK' => 'Can\'t reach PLATERA. Check your connection.',
          'VALIDATION_FAILED' => 'This name can\'t be used.',
          _ => 'Something went wrong. Please try again.',
        };
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final email = ref.watch(sessionProvider).profile?.email ?? '';
    return Scaffold(
      appBar: AppBar(title: const Text('Your account')),
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(AppSpacing.large),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: Form(
                key: _form,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    if (_error != null) ...[
                      FormErrorBanner(message: _error!),
                      const SizedBox(height: AppSpacing.medium),
                    ],
                    Text(
                      'Email',
                      style: Theme.of(context).textTheme.labelMedium,
                    ),
                    Text(email, style: Theme.of(context).textTheme.bodyLarge),
                    const SizedBox(height: AppSpacing.large),
                    TextFormField(
                      controller: _name,
                      enabled: !_busy,
                      textCapitalization: TextCapitalization.words,
                      textInputAction: TextInputAction.done,
                      autofillHints: const [AutofillHints.name],
                      decoration: const InputDecoration(
                        labelText: 'Name (optional)',
                        helperText: 'Leave empty to remove it.',
                      ),
                      // Java counts characters the same way: code points.
                      validator: (value) =>
                          (value ?? '').trim().runes.length >
                              AccountScreen.maxNameLength
                          ? 'Use at most ${AccountScreen.maxNameLength} characters.'
                          : null,
                      onFieldSubmitted: (_) => _save(),
                    ),
                    const SizedBox(height: AppSpacing.medium),
                    BusyButton(
                      label: 'Save name',
                      busy: _busy,
                      onPressed: _save,
                    ),
                    const SizedBox(height: AppSpacing.large),
                    TextButton.icon(
                      onPressed: () => ChangePasswordScreen.open(context),
                      icon: const Icon(Icons.key_outlined),
                      label: const Text('Change password'),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
