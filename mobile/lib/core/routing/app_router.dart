import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../features/marketplace/marketplace_routes.dart';
import '../../features/administration/administration_routes.dart';
import '../../features/administration/presentation/account_screen.dart';
import '../../features/administration/presentation/admin_home.dart';
import '../../features/merchant/presentation/merchant_home.dart';
import '../network/api_client.dart';
import '../session/session.dart';
import '../theme/app_theme.dart';
import '../widgets/shared_widgets.dart';

const _loadingPath = '/loading';

/// Navigation only improves the experience: Java enforces every permission.
final routerProvider = Provider<GoRouter>((ref) {
  final sessionChanges = ValueNotifier(ref.read(sessionProvider));
  ref.listen(sessionProvider, (_, session) => sessionChanges.value = session);

  final root = GlobalKey<NavigatorState>();
  final router = GoRouter(
    navigatorKey: root,
    initialLocation: _loadingPath,
    refreshListenable: sessionChanges,
    redirect: (_, state) => redirectFor(sessionChanges.value, state.uri.path),
    errorBuilder: (_, _) =>
        const Scaffold(body: Center(child: Text('Page unavailable'))),
    routes: [
      GoRoute(path: _loadingPath, builder: (_, _) => const LoadingScreen()),
      GoRoute(
        path: AdministrationPaths.connection,
        builder: (_, _) => const WelcomeScreen(),
      ),
      ...administrationRoutes,
      ...marketplaceRoutes(root),
      for (final role in UserRole.values)
        if (role != UserRole.customer)
          GoRoute(
            path: role.home,
            builder: (_, _) => switch (role) {
              UserRole.admin => const AdminHome(),
              // Approved merchants get the workspace; pending/rejected keep
              // the RoleHome approval notice (MerchantHome decides).
              UserRole.merchant => const MerchantHome(),
              _ => RoleHome(role: role),
            },
          ),
    ],
  );
  ref.onDispose(() {
    router.dispose();
    sessionChanges.dispose();
  });
  return router;
});

/// Signed-out users see public screens only; signed-in users stay inside their role's area.
String? redirectFor(SessionState session, String path) {
  switch (session.status) {
    case SessionStatus.restoring || SessionStatus.unreachable:
      return path == _loadingPath ? null : _loadingPath;
    case SessionStatus.signedOut:
      return AdministrationPaths.public.contains(path)
          ? null
          : AdministrationPaths.signIn;
    case SessionStatus.signedIn:
      if (path == AdministrationPaths.connection) return null;
      final home = session.role!.home;
      return path == home || path.startsWith('$home/') ? null : home;
  }
}

class LoadingScreen extends ConsumerWidget {
  const LoadingScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final session = ref.read(sessionProvider.notifier);
    if (ref.watch(sessionProvider).status == SessionStatus.unreachable) {
      return Scaffold(
        body: SafeArea(
          child: Column(
            children: [
              Expanded(
                child: ErrorState(
                  title: 'Can\'t reach PLATERA',
                  message:
                      'You\'re still signed in. Check your connection, then '
                      'try again.',
                  retry: session.retry,
                ),
              ),
              TextButton(
                onPressed: session.signOut,
                child: const Text('Use another account'),
              ),
              const SizedBox(height: AppSpacing.medium),
            ],
          ),
        ),
      );
    }
    return const Scaffold(
      body: Center(
        child: CircularProgressIndicator(semanticsLabel: 'Loading PLATERA'),
      ),
    );
  }
}

class WelcomeScreen extends ConsumerStatefulWidget {
  const WelcomeScreen({super.key});

  @override
  ConsumerState<WelcomeScreen> createState() => _WelcomeScreenState();
}

class _WelcomeScreenState extends ConsumerState<WelcomeScreen> {
  bool _checking = false;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final connection = _checking ? ref.watch(apiReadinessProvider) : null;
    return Scaffold(
      appBar: AppBar(
        title: const Text('PLATERA'),
        leading: BackButton(
          onPressed: () => context.go(AdministrationPaths.signIn),
        ),
      ),
      body: SafeArea(
        child: Center(
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 640),
            child: ListView(
              padding: const EdgeInsets.all(AppSpacing.large),
              children: [
                Text(
                  'Surplus food, ready for pickup',
                  style: theme.textTheme.headlineMedium,
                ),
                const SizedBox(height: AppSpacing.medium),
                const Text(
                  'PLATERA helps you plan meals with discounted ingredients from local stores.',
                ),
                const SizedBox(height: AppSpacing.large),
                Card(
                  child: Padding(
                    padding: const EdgeInsets.all(AppSpacing.medium),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        Text(
                          'Service connection',
                          style: theme.textTheme.titleMedium,
                        ),
                        const SizedBox(height: AppSpacing.small),
                        if (connection != null)
                          connection.when(
                            loading: () => const LoadingState(),
                            data: (ready) => Text(
                              ready
                                  ? 'Services online'
                                  : 'Services unavailable',
                            ),
                            error: (_, _) =>
                                const Text('Could not reach the service.'),
                          ),
                        const SizedBox(height: AppSpacing.small),
                        FilledButton(
                          onPressed: connection?.isLoading == true
                              ? null
                              : () {
                                  if (_checking) {
                                    ref.invalidate(apiReadinessProvider);
                                  } else {
                                    setState(() => _checking = true);
                                  }
                                },
                          child: const Text('Check connection'),
                        ),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class RoleHome extends ConsumerWidget {
  const RoleHome({required this.role, super.key});
  final UserRole role;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final title = switch (role) {
      UserRole.customer => 'Marketplace',
      UserRole.merchant => 'Merchant dashboard',
      UserRole.admin => 'Administration',
    };
    final profile = ref.watch(sessionProvider).profile;
    final email = profile?.email;
    final approvalNotice = switch (profile?.merchantApproval) {
      MerchantApproval.pending => (
        Icons.hourglass_top,
        'Your store is waiting for approval',
        'The PLATERA team is checking your store. You can list food once '
            'it is approved.',
      ),
      MerchantApproval.rejected => (
        Icons.block,
        'Your store was not approved',
        'Contact PLATERA support if you think this is a mistake.',
      ),
      _ => null,
    };
    return Scaffold(
      appBar: AppBar(
        title: Text(title),
        actions: [
          // Pending and rejected merchants can still manage their name and
          // password (ADM-003 account screen).
          IconButton(
            onPressed: () => AccountScreen.open(context),
            icon: const Icon(Icons.account_circle_outlined),
            tooltip: 'Your account',
          ),
          IconButton(
            onPressed: () => ref.read(sessionProvider.notifier).signOut(),
            icon: const Icon(Icons.logout),
            tooltip: 'Sign out',
          ),
        ],
      ),
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (email != null)
            Padding(
              padding: const EdgeInsets.all(AppSpacing.medium),
              child: Card(
                child: ListTile(
                  leading: CircleAvatar(child: Text(email[0].toUpperCase())),
                  title: Text(email),
                  subtitle: Text('Signed in as ${role.apiValue.toLowerCase()}'),
                ),
              ),
            ),
          if (approvalNotice != null)
            Padding(
              padding: const EdgeInsets.symmetric(
                horizontal: AppSpacing.medium,
              ),
              child: Card(
                color: Theme.of(context).colorScheme.secondaryContainer,
                child: ListTile(
                  leading: Icon(approvalNotice.$1),
                  title: Text(approvalNotice.$2),
                  subtitle: Text(approvalNotice.$3),
                ),
              ),
            ),
          const Expanded(
            child: EmptyState(
              message: 'This workspace is awaiting its first feature.',
            ),
          ),
        ],
      ),
    );
  }
}
