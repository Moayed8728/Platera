import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/session/session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/admin_api.dart';
import 'admin_lists.dart';

const adminRoleLabels = {
  UserRole.customer: 'Customer',
  UserRole.merchant: 'Store',
  UserRole.admin: 'Administrator',
};

/// Read-only details of one account, fetched fresh from Java.
class AccountDetailSheet extends ConsumerStatefulWidget {
  const AccountDetailSheet({required this.userId, super.key});

  final String userId;

  static Future<void> open(BuildContext context, String userId) =>
      showModalBottomSheet<void>(
        context: context,
        isScrollControlled: true,
        useSafeArea: true,
        showDragHandle: true,
        builder: (_) => AccountDetailSheet(userId: userId),
      );

  @override
  ConsumerState<AccountDetailSheet> createState() => _AccountDetailSheetState();
}

class _AccountDetailSheetState extends ConsumerState<AccountDetailSheet> {
  late Future<AdminUserDetail> _detail = _load();

  Future<AdminUserDetail> _load() =>
      ref.read(adminApiProvider).user(widget.userId);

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
      ],
    );
  }
}
