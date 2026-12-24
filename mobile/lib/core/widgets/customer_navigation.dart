import 'package:flutter/material.dart';

/// Customer destinations from the approved PLATERA navigation specification.
/// Route registration and session redirects remain owned by GoRouter.
class CustomerNavigationBar extends StatelessWidget {
  const CustomerNavigationBar({
    required this.selectedIndex,
    required this.onDestinationSelected,
    super.key,
  });

  final int selectedIndex;
  final ValueChanged<int> onDestinationSelected;

  @override
  Widget build(BuildContext context) {
    assert(selectedIndex >= 0 && selectedIndex < 4);
    final media = MediaQuery.of(context);
    final compactLargeText =
        media.size.width < 420 && media.textScaler.scale(1) > 1.3;
    final destinations = const [
      NavigationDestination(
        icon: Icon(Icons.explore_outlined),
        selectedIcon: Icon(Icons.explore),
        label: 'Discover',
      ),
      NavigationDestination(
        icon: Icon(Icons.restaurant_menu_outlined),
        selectedIcon: Icon(Icons.restaurant_menu),
        label: 'Meals',
      ),
      NavigationDestination(
        icon: Icon(Icons.receipt_long_outlined),
        selectedIcon: Icon(Icons.receipt_long),
        label: 'Orders',
      ),
      NavigationDestination(
        icon: Icon(Icons.person_outline),
        selectedIcon: Icon(Icons.person),
        label: 'Profile',
      ),
    ];
    return NavigationBar(
      selectedIndex: selectedIndex,
      onDestinationSelected: onDestinationSelected,
      destinations: destinations,
      labelBehavior: compactLargeText
          ? NavigationDestinationLabelBehavior.onlyShowSelected
          : NavigationDestinationLabelBehavior.alwaysShow,
    );
  }
}

/// Shared customer shell. Feature owners supply body and destination routes.
class CustomerNavigationShell extends StatelessWidget {
  const CustomerNavigationShell({
    required this.title,
    required this.selectedIndex,
    required this.onDestinationSelected,
    required this.child,
    this.cartItemCount = 0,
    this.onCartPressed,
    this.actions = const [],
    super.key,
  });

  final String title;
  final int selectedIndex;
  final ValueChanged<int> onDestinationSelected;
  final Widget child;
  final int cartItemCount;
  final VoidCallback? onCartPressed;
  final List<Widget> actions;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(title),
        actions: [
          if (onCartPressed != null)
            IconButton(
              tooltip: cartItemCount == 0
                  ? 'Shopping cart, empty'
                  : 'Shopping cart, $cartItemCount items',
              onPressed: onCartPressed,
              icon: Badge(
                isLabelVisible: cartItemCount > 0,
                label: Text('$cartItemCount'),
                child: const Icon(Icons.shopping_bag_outlined),
              ),
            ),
          ...actions,
        ],
      ),
      body: child,
      bottomNavigationBar: CustomerNavigationBar(
        selectedIndex: selectedIndex,
        onDestinationSelected: onDestinationSelected,
      ),
    );
  }
}
