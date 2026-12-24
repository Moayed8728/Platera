import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/session/session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/admin_api.dart';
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

  @override
  Widget build(BuildContext context) {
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
        child: switch (_tab) {
          0 => const _OverviewTab(),
          1 => const _StoresTab(),
          2 => const _ListingsTab(),
          3 => const _UsersTab(),
          _ => const _ActivityTab(),
        },
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tab,
        onDestinationSelected: (index) => setState(() => _tab = index),
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.dashboard_outlined),
            selectedIcon: Icon(Icons.dashboard),
            label: 'Overview',
          ),
          NavigationDestination(
            icon: Icon(Icons.storefront_outlined),
            selectedIcon: Icon(Icons.storefront),
            label: 'Stores',
          ),
          NavigationDestination(
            icon: Icon(Icons.inventory_2_outlined),
            selectedIcon: Icon(Icons.inventory_2),
            label: 'Listings',
          ),
          NavigationDestination(
            icon: Icon(Icons.people_outline),
            selectedIcon: Icon(Icons.people),
            label: 'Accounts',
          ),
          NavigationDestination(icon: Icon(Icons.history), label: 'Activity'),
        ],
      ),
    );
  }
}

/// Loads [load] and shows loading, error, empty and data states, with
/// pull-to-refresh. [reload] lets children refresh after a change.
class _Loader<T> extends StatefulWidget {
  const _Loader({
    required this.load,
    required this.builder,
    this.isEmpty,
    this.emptyMessage = 'Nothing here yet.',
    super.key,
  });

  final Future<T> Function() load;
  final Widget Function(BuildContext context, T data, VoidCallback reload)
  builder;
  final bool Function(T data)? isEmpty;
  final String emptyMessage;

  @override
  State<_Loader<T>> createState() => _LoaderState<T>();
}

class _LoaderState<T> extends State<_Loader<T>> {
  late Future<T> _future = widget.load();

  @override
  void didUpdateWidget(covariant _Loader<T> old) {
    super.didUpdateWidget(old);
    if (old.key != widget.key) _future = widget.load();
  }

  void _reload() {
    if (!mounted) return;
    setState(() {
      _future = widget.load();
    });
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<T>(
      future: _future,
      builder: (context, snapshot) {
        if (snapshot.connectionState != ConnectionState.done) {
          return const Align(
            alignment: Alignment.topCenter,
            child: LoadingState(),
          );
        }
        if (snapshot.hasError) {
          return Center(
            child: ErrorState(
              message: _message(snapshot.error),
              retry: _reload,
            ),
          );
        }
        final data = snapshot.data as T;
        return RefreshIndicator(
          onRefresh: () async {
            _reload();
            await _future.catchError((_) => data);
          },
          child: widget.isEmpty?.call(data) ?? false
              ? ListView(children: [EmptyState(message: widget.emptyMessage)])
              : widget.builder(context, data, _reload),
        );
      },
    );
  }
}

String _message(Object? error) => switch (error) {
  AdminFailure(code: 'NETWORK') =>
    'Can\'t reach PLATERA. Check your connection.',
  AdminFailure(code: 'ALREADY_DECIDED') =>
    'Another administrator already decided this store.',
  AdminFailure(code: 'MODERATION_UNCHANGED') =>
    'This listing was already changed by someone else.',
  AdminFailure(code: 'MERCHANT_NOT_FOUND' || 'LISTING_NOT_FOUND') =>
    'This item no longer exists.',
  _ => 'Something went wrong. Please try again.',
};

String _date(DateTime value) {
  final local = value.toLocal();
  String two(int n) => n.toString().padLeft(2, '0');
  return '${local.year}-${two(local.month)}-${two(local.day)} '
      '${two(local.hour)}:${two(local.minute)}';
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
    messenger.showSnackBar(SnackBar(content: Text(_message(error))));
  }
  reload();
}

class _OverviewTab extends ConsumerWidget {
  const _OverviewTab();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return _Loader<AdminOverview>(
      load: ref.read(adminApiProvider).overview,
      builder: (context, overview, _) {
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
        return GridView.extent(
          maxCrossAxisExtent: 220,
          childAspectRatio: 1.5,
          padding: const EdgeInsets.all(AppSpacing.medium),
          mainAxisSpacing: AppSpacing.small,
          crossAxisSpacing: AppSpacing.small,
          children: [
            for (final (label, value, icon) in tiles)
              Card(
                child: Padding(
                  padding: const EdgeInsets.all(AppSpacing.medium),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Icon(icon, color: Theme.of(context).colorScheme.primary),
                      Text(
                        '$value',
                        style: Theme.of(context).textTheme.headlineSmall,
                      ),
                      Text(label, maxLines: 1, overflow: TextOverflow.ellipsis),
                    ],
                  ),
                ),
              ),
          ],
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
        Padding(
          padding: const EdgeInsets.all(AppSpacing.medium),
          child: SegmentedButton<MerchantApproval>(
            segments: const [
              ButtonSegment(
                value: MerchantApproval.pending,
                label: Text('Waiting'),
              ),
              ButtonSegment(
                value: MerchantApproval.approved,
                label: Text('Approved'),
              ),
              ButtonSegment(
                value: MerchantApproval.rejected,
                label: Text('Rejected'),
              ),
            ],
            selected: {_filter},
            showSelectedIcon: false,
            onSelectionChanged: (choice) =>
                setState(() => _filter = choice.first),
          ),
        ),
        Expanded(
          child: _Loader<List<MerchantApplication>>(
            key: ValueKey(_filter),
            load: () => api.merchants(_filter),
            isEmpty: (items) => items.isEmpty,
            emptyMessage: _filter == MerchantApproval.pending
                ? 'No stores are waiting for approval.'
                : 'No stores here.',
            builder: (context, items, reload) => ListView.separated(
              itemCount: items.length,
              separatorBuilder: (_, _) => const Divider(height: 1),
              itemBuilder: (context, index) {
                final store = items[index];
                return ListTile(
                  leading: CircleAvatar(
                    child: Text(store.email[0].toUpperCase()),
                  ),
                  title: Text(store.email),
                  subtitle: Text(
                    store.decisionReason == null
                        ? 'Registered ${_date(store.registeredAt)}'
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
        Padding(
          padding: const EdgeInsets.all(AppSpacing.medium),
          child: SegmentedButton<_ListingFilter>(
            segments: const [
              ButtonSegment(value: _ListingFilter.all, label: Text('All')),
              ButtonSegment(
                value: _ListingFilter.visible,
                label: Text('Visible'),
              ),
              ButtonSegment(
                value: _ListingFilter.hidden,
                label: Text('Hidden'),
              ),
            ],
            selected: {_filter},
            showSelectedIcon: false,
            onSelectionChanged: (choice) =>
                setState(() => _filter = choice.first),
          ),
        ),
        Expanded(
          child: _Loader<List<ModeratedListing>>(
            key: ValueKey(_filter),
            load: () => api.listings(
              hidden: switch (_filter) {
                _ListingFilter.all => null,
                _ListingFilter.visible => false,
                _ListingFilter.hidden => true,
              },
            ),
            isEmpty: (items) => items.isEmpty,
            emptyMessage: 'No listings here.',
            builder: (context, items, reload) => ListView.separated(
              itemCount: items.length,
              separatorBuilder: (_, _) => const Divider(height: 1),
              itemBuilder: (context, index) {
                final listing = items[index];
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
                    '${listing.merchantActive ? '' : ' · Off by store'}',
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

/// Read-only account directory with email search and a role filter.
class _UsersTab extends ConsumerStatefulWidget {
  const _UsersTab();

  @override
  ConsumerState<_UsersTab> createState() => _UsersTabState();
}

class _UsersTabState extends ConsumerState<_UsersTab> {
  final _search = TextEditingController();
  String _query = '';
  _RoleFilter _role = _RoleFilter.all;

  static const _roleLabels = {
    UserRole.customer: 'Customer',
    UserRole.merchant: 'Store',
    UserRole.admin: 'Administrator',
  };

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  String _describe(AdminUser user) {
    final parts = [
      _roleLabels[user.role]!,
      if (user.merchantApproval == MerchantApproval.pending) 'Waiting',
      if (user.merchantApproval == MerchantApproval.rejected) 'Rejected',
      if (!user.active) 'Disabled',
      'Joined ${_date(user.createdAt)}',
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
          child: TextField(
            controller: _search,
            textInputAction: TextInputAction.search,
            maxLength: 254,
            decoration: const InputDecoration(
              labelText: 'Search by email',
              prefixIcon: Icon(Icons.search),
              counterText: '',
            ),
            onSubmitted: (value) => setState(() => _query = value.trim()),
          ),
        ),
        Padding(
          padding: const EdgeInsets.all(AppSpacing.medium),
          child: SegmentedButton<_RoleFilter>(
            segments: const [
              ButtonSegment(value: _RoleFilter.all, label: Text('All')),
              ButtonSegment(
                value: _RoleFilter.customer,
                label: Text('Customers'),
              ),
              ButtonSegment(value: _RoleFilter.merchant, label: Text('Stores')),
              ButtonSegment(value: _RoleFilter.admin, label: Text('Admins')),
            ],
            selected: {_role},
            showSelectedIcon: false,
            onSelectionChanged: (choice) =>
                setState(() => _role = choice.first),
          ),
        ),
        Expanded(
          child: _Loader<List<AdminUser>>(
            key: ValueKey((_query, _role)),
            load: () => api.users(query: _query, role: _role.role),
            isEmpty: (items) => items.isEmpty,
            emptyMessage: 'No accounts match.',
            builder: (context, items, _) => ListView.separated(
              itemCount: items.length,
              separatorBuilder: (_, _) => const Divider(height: 1),
              itemBuilder: (context, index) {
                final user = items[index];
                return ListTile(
                  leading: Icon(
                    user.active
                        ? Icons.person_outline
                        : Icons.person_off_outlined,
                  ),
                  title: Text(user.email),
                  subtitle: Text(_describe(user)),
                );
              },
            ),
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
    return _Loader<List<AuditEntry>>(
      load: ref.read(adminApiProvider).audit,
      isEmpty: (items) => items.isEmpty,
      emptyMessage: 'No administrator decisions yet.',
      builder: (context, items, _) => ListView.separated(
        itemCount: items.length,
        separatorBuilder: (_, _) => const Divider(height: 1),
        itemBuilder: (context, index) {
          final entry = items[index];
          final (label, icon) =
              _labels[entry.action] ?? (entry.action, Icons.info_outline);
          return ListTile(
            leading: Icon(icon),
            title: Text(label),
            subtitle: Text(
              '${entry.reason}\n${entry.actorEmail} · ${_date(entry.occurredAt)}',
            ),
            isThreeLine: true,
          );
        },
      ),
    );
  }
}
