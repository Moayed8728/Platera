import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/session/session.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/customer_navigation.dart';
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

class CustomerProfileScreen extends ConsumerWidget {
  const CustomerProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final profile = ref.watch(sessionProvider).profile;
    final name = profile?.displayName;
    final title = name == null || name.trim().isEmpty ? 'Your profile' : name;
    final theme = Theme.of(context);
    return ShoppingPage(
      children: [
        Container(
          padding: const EdgeInsets.all(20),
          decoration: BoxDecoration(
            color: const Color(0xFF183D32),
            borderRadius: BorderRadius.circular(18),
          ),
          child: Row(
            children: [
              CircleAvatar(
                radius: 25,
                backgroundColor: const Color(0xFFC8EE81),
                foregroundColor: const Color(0xFF183D32),
                child: name == null || name.trim().isEmpty
                    ? const Icon(Icons.person_outline)
                    : Text(name.trim().characters.first.toUpperCase()),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      title,
                      style: theme.textTheme.titleLarge?.copyWith(
                        color: Colors.white,
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                    if (profile != null)
                      Text(
                        profile.email,
                        style: const TextStyle(color: Colors.white),
                      ),
                  ],
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: AppSpacing.medium),
        ListTile(
          leading: const Icon(Icons.receipt_long_outlined),
          title: const Text('Order history'),
          trailing: const Icon(Icons.chevron_right),
          onTap: () => context.go('/customer/orders'),
        ),
        const Divider(height: 1),
        ListTile(
          leading: const Icon(Icons.kitchen_outlined),
          title: const Text('My pantry'),
          trailing: const Icon(Icons.chevron_right),
          onTap: () => context.push('/customer/meals/pantry'),
        ),
        const Divider(height: 1),
        ListTile(
          leading: const Icon(Icons.favorite_outline),
          title: const Text('Personalization'),
          trailing: const Icon(Icons.chevron_right),
          onTap: () => context.push('/customer/meals/personalization'),
        ),
        const Divider(height: 1),
        ListTile(
          leading: const Icon(Icons.manage_accounts_outlined),
          title: const Text('Name and password'),
          trailing: const Icon(Icons.chevron_right),
          onTap: () => AccountScreen.open(context),
        ),
      ],
    );
  }
}
