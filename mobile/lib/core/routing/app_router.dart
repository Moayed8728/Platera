import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../network/api_client.dart';
import '../session/session.dart';
import '../theme/app_theme.dart';
import '../widgets/shared_widgets.dart';

final routerProvider = Provider<GoRouter>((ref) {
  final sessionChanges = ValueNotifier(ref.read(sessionProvider));
  ref.listen(sessionProvider, (_, role) => sessionChanges.value = role);

  final router = GoRouter(
    refreshListenable: sessionChanges,
    redirect: (_, state) {
      final role = sessionChanges.value;
      final path = state.uri.path;
      if (path == '/' ||
          UserRole.values.any(
            (value) => path == value.home || path.startsWith('${value.home}/'),
          )) {
        final home = role?.home ?? '/';
        return (path == home || path.startsWith('$home/') && role != null)
            ? null
            : home;
      }
      return null;
    },
    errorBuilder: (_, _) =>
        const Scaffold(body: Center(child: Text('Page unavailable'))),
    routes: [
      GoRoute(path: '/', builder: (_, _) => const WelcomeScreen()),
      for (final role in UserRole.values)
        GoRoute(
          path: role.home,
          builder: (_, _) => RoleHome(role: role),
        ),
    ],
  );
  ref.onDispose(() {
    router.dispose();
    sessionChanges.dispose();
  });
  return router;
});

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
      appBar: AppBar(title: const Text('PLATERA')),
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

class RoleHome extends StatelessWidget {
  const RoleHome({required this.role, super.key});
  final UserRole role;

  @override
  Widget build(BuildContext context) {
    final title = switch (role) {
      UserRole.customer => 'Marketplace',
      UserRole.merchant => 'Merchant dashboard',
      UserRole.admin => 'Administration',
    };
    return Scaffold(
      appBar: AppBar(title: Text(title)),
      body: const EmptyState(
        message: 'This workspace is awaiting its first feature.',
      ),
    );
  }
}
