import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/session/session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/admin_api.dart';
import 'admin_actions.dart';
import 'admin_lists.dart';
import 'auth_widgets.dart';

const adminRoleLabels = {
  UserRole.customer: 'Customer',
  UserRole.merchant: 'Store',
  UserRole.admin: 'Administrator',
};

/// Details of one account, fetched fresh from Java, with the audited disable or
/// enable action.
class AccountDetailSheet extends ConsumerStatefulWidget {
  const AccountDetailSheet({required this.userId, this.onChanged, super.key});

  final String userId;

  /// Called after a status change so the list behind can reload.
  final VoidCallback? onChanged;

  static Future<void> open(
    BuildContext context,
    String userId, {
    VoidCallback? onChanged,
  }) => showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    showDragHandle: true,
    builder: (_) => AccountDetailSheet(userId: userId, onChanged: onChanged),
  );

  @override
  ConsumerState<AccountDetailSheet> createState() => _AccountDetailSheetState();
}

class _AccountDetailSheetState extends ConsumerState<AccountDetailSheet> {
  late Future<AdminUserDetail> _detail = _load();
  bool _busy = false;
  Object? _error;

  Future<AdminUserDetail> _load() =>
      ref.read(adminApiProvider).user(widget.userId);

  Future<void> _setActive(AdminUser user, bool active) async {
    final reason = await askAdminReason(
      context,
      title: active ? 'Enable ${user.email}?' : 'Disable ${user.email}?',
      action: active ? 'Enable' : 'Disable',
      destructive: !active,
    );
    if (reason == null || !mounted) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final updated = await ref
          .read(adminApiProvider)
          .setUserActive(user.id, active: active, reason: reason);
      widget.onChanged?.call();
      if (!mounted) return;
      setState(() {
        _detail = Future.value(updated);
      });
    } on Object catch (error) {
      if (!mounted) return;
      setState(() {
        _error = error;
        // Another administrator may have changed it, so show the real state.
        _detail = _load();
      });
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      padding: const EdgeInsets.fromLTRB(
        AppSpacing.large,
        0,
        AppSpacing.large,
        AppSpacing.large,
      ),
      child: FutureBuilder<AdminUserDetail>(
        future: _detail,
        builder: (context, snapshot) {
          if (snapshot.connectionState != ConnectionState.done) {
            return const LoadingState(label: 'Loading account');
          }
          if (snapshot.hasError) {
            return ErrorState(
              message: adminMessage(snapshot.error),
              retry: () => setState(() {
                _detail = _load();
              }),
            );
          }
          return _content(context, snapshot.requireData);
        },
      ),
    );
  }

  Widget _content(BuildContext context, AdminUserDetail detail) {
    final user = detail.user;
    final text = Theme.of(context).textTheme;
    final rows = [
      ('Type', adminRoleLabels[user.role]!),
      ('Status', user.active ? 'Active' : 'Disabled'),
      if (user.merchantApproval case final approval?)
        (
          'Store approval',
          switch (approval) {
            MerchantApproval.pending => 'Waiting',
            MerchantApproval.approved => 'Approved',
            MerchantApproval.rejected => 'Rejected',
          },
        ),
      if (detail.decisionReason case final reason?) ('Decision reason', reason),
      if (detail.decidedAt case final decided?) ('Decided', adminDate(decided)),
      ('Joined', adminDate(user.createdAt)),
      ('Password', detail.hasPassword ? 'Set' : 'Not set, so can\'t sign in'),
      ('Account ID', user.id),
    ];
    final own = user.id == ref.read(sessionProvider).profile?.id;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          header: true,
          child: Text(user.email, style: text.titleLarge),
        ),
        const SizedBox(height: AppSpacing.medium),
        for (final (label, value) in rows)
          Padding(
            padding: const EdgeInsets.only(bottom: AppSpacing.regular),
            child: MergeSemantics(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(label, style: text.labelMedium),
                  Text(value, style: text.bodyLarge),
                ],
              ),
            ),
          ),
        if (_error != null)
          Padding(
            padding: const EdgeInsets.only(bottom: AppSpacing.regular),
            child: FormErrorBanner(message: adminMessage(_error)),
          ),
        if (own)
          const Text('This is your account, so you can\'t disable it.')
        else ...[
          Text(
            user.active
                ? 'Disabling signs this account out everywhere and blocks sign-in.'
                : 'Enabling lets this account sign in again.',
          ),
          const SizedBox(height: AppSpacing.regular),
          BusyButton(
            label: user.active ? 'Disable account' : 'Enable account',
            busy: _busy,
            onPressed: () => _setActive(user, !user.active),
          ),
        ],
      ],
    );
  }
}
