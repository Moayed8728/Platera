import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/session/session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/admin_api.dart';
import 'account_detail_sheet.dart';
import 'admin_lists.dart';
import 'change_password_screen.dart';

/// Administrator workspace: overview, store approvals, listing moderation, the
/// account directory and the audit log. Java enforces the ADMIN role; these
/// screens only call it.
class AdminHome extends ConsumerStatefulWidget {
  const AdminHome({super.key});

  @override
  ConsumerState<AdminHome> createState() => _AdminHomeState();
}

class _AdminHomeState extends ConsumerState<AdminHome> {
  int _tab = 0;

  static const _titles = [
    'Overview',
    'Store approvals',
    'Listings',
    'Accounts',
    'Activity',
  ];

  static const _destinations = [
    (Icons.dashboard_outlined, Icons.dashboard, 'Overview'),
    (Icons.storefront_outlined, Icons.storefront, 'Stores'),
    (Icons.inventory_2_outlined, Icons.inventory_2, 'Listings'),
    (Icons.people_outline, Icons.people, 'Accounts'),
    (Icons.history, Icons.history, 'Activity'),
  ];

  void _select(int index) => setState(() => _tab = index);

  @override
  Widget build(BuildContext context) {
    final wide = MediaQuery.sizeOf(context).width >= 840;
    return Scaffold(
      appBar: AppBar(
        title: Text(_titles[_tab]),
        actions: [
          IconButton(
            onPressed: () => ChangePasswordScreen.open(context),
            icon: const Icon(Icons.key_outlined),
            tooltip: 'Change password',
          ),
          IconButton(
            onPressed: () => ref.read(sessionProvider.notifier).signOut(),
            icon: const Icon(Icons.logout),
            tooltip: 'Sign out',
          ),
        ],
      ),
      body: SafeArea(
        child: Row(
          children: [
            if (wide)
              NavigationRail(
                scrollable: true,
                labelType: NavigationRailLabelType.all,
                selectedIndex: _tab,
                onDestinationSelected: _select,
                destinations: [
                  for (final (icon, selected, label) in _destinations)
                    NavigationRailDestination(
                      icon: Icon(icon),
                      selectedIcon: Icon(selected),
                      label: Text(label),
                    ),
                ],
              ),
            // Keyed so that filters survive resizing across the breakpoint.
            Expanded(
              key: const ValueKey('admin-content'),
              child: Align(
                alignment: Alignment.topCenter,
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 960),
                  child: switch (_tab) {
                    0 => const _OverviewTab(),
                    1 => const _StoresTab(),
                    2 => const _ListingsTab(),
                    3 => const _UsersTab(),
                    _ => const _ActivityTab(),
                  },
                ),
              ),
            ),
          ],
        ),
      ),
      bottomNavigationBar: wide
          ? null
          : NavigationBar(
              selectedIndex: _tab,
              onDestinationSelected: _select,
              destinations: [
                for (final (icon, selected, label) in _destinations)
                  NavigationDestination(
                    icon: Icon(icon),
                    selectedIcon: Icon(selected),
                    label: label,
                  ),
              ],
            ),
    );
  }
}

/// Asks for the reason that is shown to the merchant and kept in the audit log.
Future<String?> _askReason(
  BuildContext context, {
  required String title,
  required String action,
  bool destructive = false,
}) => showDialog<String>(
  context: context,
  builder: (_) =>
      _ReasonDialog(title: title, action: action, destructive: destructive),
);

class _ReasonDialog extends StatefulWidget {
  const _ReasonDialog({
    required this.title,
    required this.action,
    required this.destructive,
  });

  final String title;
  final String action;
  final bool destructive;

  @override
  State<_ReasonDialog> createState() => _ReasonDialogState();
}

class _ReasonDialogState extends State<_ReasonDialog> {
  final _form = GlobalKey<FormState>();
  final _reason = TextEditingController();

  @override
  void dispose() {
    _reason.dispose();
    super.dispose();
  }

  void _submit() {
    if (_form.currentState!.validate()) {
      Navigator.pop(context, _reason.text.trim());
    }
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return AlertDialog(
      title: Text(widget.title),
      content: Form(
        key: _form,
        child: TextFormField(
          controller: _reason,
          autofocus: true,
          maxLength: 500,
          minLines: 2,
          maxLines: 4,
          decoration: const InputDecoration(
            labelText: 'Reason',
            helperText: 'Saved in the activity log.',
          ),
          validator: (value) =>
              (value ?? '').trim().isEmpty ? 'Enter a reason.' : null,
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          style: widget.destructive
              ? FilledButton.styleFrom(backgroundColor: scheme.error)
              : null,
          onPressed: _submit,
          child: Text(widget.action),
        ),
      ],
    );
  }
}

/// Runs an administrator change and reports the result.
Future<void> _apply(
  BuildContext context,
  Future<void> Function() change,
  String done,
  VoidCallback reload,
) async {
  final messenger = ScaffoldMessenger.of(context);
  try {
    await change();
    messenger.showSnackBar(SnackBar(content: Text(done)));
  } on Object catch (error) {
    messenger.showSnackBar(SnackBar(content: Text(adminMessage(error))));
  }
  reload();
}

class _OverviewTab extends ConsumerStatefulWidget {
  const _OverviewTab();

  @override
  ConsumerState<_OverviewTab> createState() => _OverviewTabState();
}

class _OverviewTabState extends ConsumerState<_OverviewTab> {
  late Future<AdminOverview> _overview = _load();

  Future<AdminOverview> _load() => ref.read(adminApiProvider).overview();

  void _reload() => setState(() {
    _overview = _load();
  });

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<AdminOverview>(
      future: _overview,
      builder: (context, snapshot) {
        if (snapshot.connectionState != ConnectionState.done) {
          return const Align(
            alignment: Alignment.topCenter,
            child: LoadingState(),
          );
        }
        if (snapshot.hasError) {
          return ErrorState(
            message: adminMessage(snapshot.error),
            retry: _reload,
          );
        }
        final overview = snapshot.requireData;
        final scaler = MediaQuery.textScalerOf(context);
        final tiles = [
          ('Customers', overview['customers'], Icons.people_outline),
          (
            'Stores approved',
            overview['merchantsApproved'],
            Icons.verified_outlined,
          ),
          ('Stores waiting', overview['merchantsPending'], Icons.hourglass_top),
          ('Stores rejected', overview['merchantsRejected'], Icons.block),
          (
            'Active stores',
            overview['storesActive'],
            Icons.storefront_outlined,
          ),
          (
            'Listings on sale',
            overview['listingsAvailable'],
            Icons.shopping_basket_outlined,
          ),
          (
            'Listings visible',
            overview['listingsVisible'],
            Icons.visibility_outlined,
          ),
          (
            'Listings hidden',
            overview['listingsHidden'],
            Icons.visibility_off_outlined,
          ),
          (
            'Administrators',
            overview['admins'],
            Icons.admin_panel_settings_outlined,
          ),
          (
            'Disabled accounts',
            overview['disabledAccounts'],
            Icons.person_off_outlined,
          ),
        ];
        return RefreshIndicator(
          onRefresh: () async {
            _reload();
            await _overview.then<void>((_) {}, onError: (_) {});
          },
          child: GridView(
            physics: const AlwaysScrollableScrollPhysics(),
            gridDelegate: SliverGridDelegateWithMaxCrossAxisExtent(
              maxCrossAxisExtent: 220,
              mainAxisSpacing: AppSpacing.small,
              crossAxisSpacing: AppSpacing.small,
              // Room for the icon, the count and a two-line label at any text size.
              mainAxisExtent:
                  72 + scaler.scale(24) * 4 / 3 + scaler.scale(14) * 20 / 7,
            ),
            padding: const EdgeInsets.all(AppSpacing.medium),
            children: [
              for (final (label, value, icon) in tiles)
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(AppSpacing.medium),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                      children: [
                        Icon(
                          icon,
                          color: Theme.of(context).colorScheme.primary,
                        ),
                        Text(
                          '$value',
                          style: Theme.of(context).textTheme.headlineSmall,
                        ),
                        Text(
                          label,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ],
                    ),
                  ),
                ),
            ],
          ),
        );
      },
    );
  }
}

class _StoresTab extends ConsumerStatefulWidget {
  const _StoresTab();

  @override
  ConsumerState<_StoresTab> createState() => _StoresTabState();
}

class _StoresTabState extends ConsumerState<_StoresTab> {
  MerchantApproval _filter = MerchantApproval.pending;

  @override
  Widget build(BuildContext context) {
    final api = ref.read(adminApiProvider);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        AdminFilterChips<MerchantApproval>(
          options: const {
            MerchantApproval.pending: 'Waiting',
            MerchantApproval.approved: 'Approved',
            MerchantApproval.rejected: 'Rejected',
          },
          selected: _filter,
          onSelected: (choice) => setState(() => _filter = choice),
        ),
        Expanded(
          child: AdminPagedList<MerchantApplication>(
            key: ValueKey(_filter),
            load: (page) => api.merchants(_filter, page: page),
            idOf: (item) => item.id,
            emptyMessage: _filter == MerchantApproval.pending
                ? 'No stores are waiting for approval.'
                : 'No stores here.',
            itemBuilder: (context, store, reload) {
              return ListTile(
                leading: CircleAvatar(
                  child: Text(store.email[0].toUpperCase()),
                ),
                title: Text(store.email),
                subtitle: Text(
                  store.decisionReason == null
                      ? 'Registered ${adminDate(store.registeredAt)}'
                      : 'Reason: ${store.decisionReason}',
                ),
                isThreeLine: false,
                trailing: store.approval == MerchantApproval.pending
                    ? Wrap(
                        spacing: 4,
                        children: [
                          IconButton.filledTonal(
                            tooltip: 'Reject ${store.email}',
                            icon: const Icon(Icons.close),
                            onPressed: () => _decide(store, false, reload),
                          ),
                          IconButton.filled(
                            tooltip: 'Approve ${store.email}',
                            icon: const Icon(Icons.check),
                            onPressed: () => _decide(store, true, reload),
                          ),
                        ],
                      )
                    : null,
              );
            },
          ),
        ),
      ],
    );
  }

  Future<void> _decide(
    MerchantApplication store,
    bool approve,
    VoidCallback reload,
  ) async {
    final reason = await _askReason(
      context,
      title: approve ? 'Approve ${store.email}?' : 'Reject ${store.email}?',
      action: approve ? 'Approve' : 'Reject',
      destructive: !approve,
    );
    if (reason == null || !mounted) return;
    await _apply(
      context,
      () => ref
          .read(adminApiProvider)
          .decideMerchant(store.id, approve: approve, reason: reason),
      approve ? 'Store approved' : 'Store rejected',
      reload,
    );
  }
}

enum _ListingFilter { all, visible, hidden }

class _ListingsTab extends ConsumerStatefulWidget {
  const _ListingsTab();

  @override
  ConsumerState<_ListingsTab> createState() => _ListingsTabState();
}

class _ListingsTabState extends ConsumerState<_ListingsTab> {
  _ListingFilter _filter = _ListingFilter.all;

  @override
  Widget build(BuildContext context) {
    final api = ref.read(adminApiProvider);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        AdminFilterChips<_ListingFilter>(
          options: const {
            _ListingFilter.all: 'All',
            _ListingFilter.visible: 'Visible',
            _ListingFilter.hidden: 'Hidden',
          },
          selected: _filter,
          onSelected: (choice) => setState(() => _filter = choice),
        ),
        Expanded(
          child: AdminPagedList<ModeratedListing>(
            key: ValueKey(_filter),
            load: (page) => api.listings(
              page: page,
              hidden: switch (_filter) {
                _ListingFilter.all => null,
                _ListingFilter.visible => false,
                _ListingFilter.hidden => true,
              },
            ),
            idOf: (item) => item.id,
            emptyMessage: 'No listings here.',
            itemBuilder: (context, listing, reload) {
              return ListTile(
                leading: Icon(
                  listing.hidden
                      ? Icons.visibility_off_outlined
                      : Icons.shopping_basket_outlined,
                ),
                title: Text(listing.productName),
                subtitle: Text(
                  '${listing.storeName} · RM ${listing.price}'
                  '${listing.hidden ? ' · Hidden' : ''}'
                  '${listing.merchantActive ? '' : ' · Off by store'}\n'
                  'Expires ${adminDate(listing.expiresAt)}',
                ),
                trailing: listing.hidden
                    ? OutlinedButton(
                        onPressed: () => _moderate(listing, false, reload),
                        child: const Text('Show'),
                      )
                    : OutlinedButton(
                        onPressed: () => _moderate(listing, true, reload),
                        child: const Text('Hide'),
                      ),
              );
            },
          ),
        ),
      ],
    );
  }

  Future<void> _moderate(
    ModeratedListing listing,
    bool hide,
    VoidCallback reload,
  ) async {
    final reason = await _askReason(
      context,
      title: hide
          ? 'Hide ${listing.productName} from customers?'
          : 'Show ${listing.productName} again?',
      action: hide ? 'Hide' : 'Show',
      destructive: hide,
    );
    if (reason == null || !mounted) return;
    await _apply(
      context,
      () => ref
          .read(adminApiProvider)
          .moderateListing(listing.id, hide: hide, reason: reason),
      hide ? 'Listing hidden' : 'Listing visible again',
      reload,
    );
  }
}

enum _RoleFilter {
  all(null),
  customer(UserRole.customer),
  merchant(UserRole.merchant),
  admin(UserRole.admin);

  const _RoleFilter(this.role);
  final UserRole? role;
}

/// Read-only account directory with email search, role and status filters.
class _UsersTab extends ConsumerStatefulWidget {
  const _UsersTab();

  @override
  ConsumerState<_UsersTab> createState() => _UsersTabState();
}

class _UsersTabState extends ConsumerState<_UsersTab> {
  final _search = TextEditingController();
  String _query = '';
  String? _queryError;
  _RoleFilter _role = _RoleFilter.all;
  bool _disabledOnly = false;

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  void _submitSearch(String value) {
    final query = value.trim();
    setState(() {
      // Java refuses longer searches.
      _queryError = query.length > 254 ? 'Use at most 254 characters.' : null;
      if (_queryError == null) _query = query;
    });
  }

  String _describe(AdminUser user) {
    final parts = [
      adminRoleLabels[user.role]!,
      if (user.merchantApproval == MerchantApproval.pending) 'Waiting',
      if (user.merchantApproval == MerchantApproval.rejected) 'Rejected',
      if (!user.active) 'Disabled',
      'Joined ${adminDate(user.createdAt)}',
    ];
    return parts.join(' · ');
  }

  @override
  Widget build(BuildContext context) {
    final api = ref.read(adminApiProvider);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(
            AppSpacing.medium,
            AppSpacing.medium,
            AppSpacing.medium,
            0,
          ),
          child: SearchFilterField(
            controller: _search,
            hintText: 'Search by email',
            errorText: _queryError,
            onChanged: (value) {
              if (value.isEmpty) _submitSearch(value);
            },
            onSubmitted: _submitSearch,
          ),
        ),
        AdminFilterChips<_RoleFilter>(
          options: const {
            _RoleFilter.all: 'All',
            _RoleFilter.customer: 'Customers',
            _RoleFilter.merchant: 'Stores',
            _RoleFilter.admin: 'Admins',
          },
          selected: _role,
          onSelected: (choice) => setState(() => _role = choice),
          trailing: FilterChip(
            label: const Text('Disabled only'),
            selected: _disabledOnly,
            onSelected: (on) => setState(() => _disabledOnly = on),
          ),
        ),
        Expanded(
          child: AdminPagedList<AdminUser>(
            key: ValueKey((_query, _role, _disabledOnly)),
            load: (page) => api.users(
              query: _query,
              role: _role.role,
              active: _disabledOnly ? false : null,
              page: page,
            ),
            idOf: (item) => item.id,
            emptyMessage: 'No accounts match.',
            itemBuilder: (context, user, _) {
              return ListTile(
                leading: Icon(
                  user.active
                      ? Icons.person_outline
                      : Icons.person_off_outlined,
                ),
                title: Text(user.email),
                subtitle: Text(_describe(user)),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => AccountDetailSheet.open(context, user.id),
              );
            },
          ),
        ),
      ],
    );
  }
}

class _ActivityTab extends ConsumerWidget {
  const _ActivityTab();

  static const _labels = {
    'MERCHANT_APPROVED': ('Store approved', Icons.verified_outlined),
    'MERCHANT_REJECTED': ('Store rejected', Icons.block),
    'LISTING_HIDDEN': ('Listing hidden', Icons.visibility_off_outlined),
    'LISTING_SHOWN': ('Listing shown', Icons.visibility_outlined),
  };

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return AdminPagedList<AuditEntry>(
      load: (page) => ref.read(adminApiProvider).audit(page: page),
      idOf: (item) => item.id,
      emptyMessage: 'No administrator decisions yet.',
      itemBuilder: (context, entry, _) {
        final (label, icon) =
            _labels[entry.action] ?? (entry.action, Icons.info_outline);
        return ListTile(
          leading: Icon(icon),
          title: Text(label),
          subtitle: Text(
            '${entry.reason}\n${entry.actorEmail} · ${adminDate(entry.occurredAt)}',
          ),
          isThreeLine: true,
        );
      },
    );
  }
}
