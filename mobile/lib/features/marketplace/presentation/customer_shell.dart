import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/session/session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/customer_navigation.dart';
import 'marketplace_discovery.dart';
import '../../administration/presentation/account_screen.dart';
import '../data/shopping_providers.dart';
import 'cart_widgets.dart';

/// Wires the shared customer navigation to the four approved destinations.
class CustomerShell extends ConsumerWidget {
  const CustomerShell({required this.shell, super.key});
  final StatefulNavigationShell shell;

  static const _titles = ['Marketplace', 'Meals', 'Orders', 'Profile'];
  static const _orders = 2;

  @override
  Widget build(BuildContext context, WidgetRef ref) => CustomerNavigationShell(
    title: _titles[shell.currentIndex],
    selectedIndex: shell.currentIndex,
    onDestinationSelected: (index) {
      // The tab stays alive, so fetch the current statuses on each visit.
      if (index == _orders) ref.invalidate(customerOrdersProvider);
      shell.goBranch(index, initialLocation: index == shell.currentIndex);
    },
    cartItemCount: ref.watch(cartProvider).value?.packages ?? 0,
    onCartPressed: () => context.push('/customer/cart'),
    actions: [
      IconButton(
        onPressed: () => ref.read(sessionProvider.notifier).signOut(),
        icon: const Icon(Icons.logout),
        tooltip: 'Sign out',
      ),
    ],
    child: shell,
  );
}

/// Shows currently available prepared food from the catalog.
class MealsComingScreen extends StatelessWidget {
  const MealsComingScreen({super.key});

  @override
  Widget build(BuildContext context) =>
      const MarketplaceDiscovery(initialCategory: 'Restaurant');
}

class CustomerProfileScreen extends ConsumerWidget {
  const CustomerProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final profile = ref.watch(sessionProvider).profile;
    final name = profile?.displayName;
    return ShoppingPage(
      children: [
        Text(
          name == null || name.isEmpty ? 'Your profile' : name,
          style: Theme.of(context).textTheme.headlineSmall,
        ),
        if (profile != null) Text(profile.email),
        const SizedBox(height: AppSpacing.medium),
        Card(
          child: ListTile(
            leading: const Icon(Icons.manage_accounts_outlined),
            title: const Text('Name and password'),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => AccountScreen.open(context),
          ),
        ),
      ],
    );
  }
}
