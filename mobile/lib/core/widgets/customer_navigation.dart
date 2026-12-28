import 'package:flutter/material.dart';

const _destinations = [
  (Icons.explore_outlined, Icons.explore, 'Discover'),
  (Icons.restaurant_menu_outlined, Icons.restaurant_menu, 'Meals'),
  (Icons.receipt_long_outlined, Icons.receipt_long, 'Orders'),
  (Icons.person_outline, Icons.person, 'Profile'),
];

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
    return NavigationBar(
      selectedIndex: selectedIndex,
      onDestinationSelected: onDestinationSelected,
      destinations: [
        for (final (icon, selected, label) in _destinations)
          NavigationDestination(
            icon: Icon(icon),
            selectedIcon: Icon(selected),
            label: label,
          ),
      ],
      labelBehavior: compactLargeText
          ? NavigationDestinationLabelBehavior.onlyShowSelected
          : NavigationDestinationLabelBehavior.alwaysShow,
    );
  }
}

/// Labelled cart action, also used by screens above the shell.
class CartIconButton extends StatelessWidget {
  const CartIconButton({
    required this.itemCount,
    required this.onPressed,
    super.key,
  });

  final int itemCount;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) => IconButton(
    tooltip: itemCount == 0
        ? 'Shopping cart, empty'
        : 'Shopping cart, $itemCount ${itemCount == 1 ? 'item' : 'items'}',
    onPressed: onPressed,
    icon: Badge(
      isLabelVisible: itemCount > 0,
      label: Text('$itemCount'),
      child: const Icon(Icons.shopping_bag_outlined),
    ),
  );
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
    // A tablet on its side has width to spare and little height.
    final wide = MediaQuery.sizeOf(context).width >= 840;
    return Scaffold(
      appBar: AppBar(
        title: Text(title),
        actions: [
          if (onCartPressed != null)
            CartIconButton(itemCount: cartItemCount, onPressed: onCartPressed!),
          ...actions,
        ],
      ),
      body: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (wide)
            SafeArea(
              right: false,
              child: NavigationRail(
                scrollable: true,
                labelType: NavigationRailLabelType.all,
                selectedIndex: selectedIndex,
                onDestinationSelected: onDestinationSelected,
                destinations: [
                  for (final (icon, selected, label) in _destinations)
                    NavigationRailDestination(
                      icon: Icon(icon),
                      selectedIcon: Icon(selected),
                      label: Text(label),
                    ),
                ],
              ),
            ),
          // Keyed so that turning the device keeps the page and its state.
          Expanded(key: const ValueKey('page'), child: child),
        ],
      ),
      bottomNavigationBar: wide
          ? null
          : CustomerNavigationBar(
              selectedIndex: selectedIndex,
              onDestinationSelected: onDestinationSelected,
            ),
    );
  }
}
