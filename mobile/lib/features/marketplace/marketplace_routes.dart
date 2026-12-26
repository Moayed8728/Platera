import 'package:flutter/widgets.dart';
import 'package:go_router/go_router.dart';

import '../cognitive/cognitive_routes.dart';
import '../cognitive/presentation/assistant_screen.dart';
import 'data/marketplace_models.dart';
import 'presentation/cart_screen.dart';
import 'presentation/checkout_screen.dart';
import 'presentation/customer_shell.dart';
import 'presentation/marketplace_screens.dart';
import 'presentation/order_screens.dart';

/// The four customer destinations share the navigation shell; detail and
/// checkout screens open above it on the [root] navigator.
List<RouteBase> marketplaceRoutes(GlobalKey<NavigatorState> root) => [
  StatefulShellRoute.indexedStack(
    builder: (_, _, shell) => CustomerShell(shell: shell),
    branches: [
      StatefulShellBranch(
        routes: [
          GoRoute(
            path: '/customer',
            builder: (_, _) => const MarketplaceHomeScreen(),
            routes: [
              GoRoute(
                path: 'stores/:storeId/listings',
                parentNavigatorKey: root,
                builder: (_, state) => MarketplaceListingsScreen(
                  store: state.extra is MarketplaceStore
                      ? state.extra as MarketplaceStore
                      : null,
                  storeId: state.pathParameters['storeId']!,
                ),
              ),
              GoRoute(
                path: 'listings/:listingId',
                parentNavigatorKey: root,
                builder: (_, state) => MarketplaceListingDetailScreen(
                  listingId: state.pathParameters['listingId']!,
                ),
              ),
              GoRoute(
                path: 'cart',
                parentNavigatorKey: root,
                builder: (_, _) => const CartScreen(),
              ),
              GoRoute(
                path: 'checkout',
                parentNavigatorKey: root,
                builder: (_, _) => const CheckoutScreen(),
              ),
            ],
          ),
        ],
      ),
      StatefulShellBranch(
        routes: [
          GoRoute(
            path: '/customer/meals',
            builder: (_, _) => const AssistantScreen(),
            routes: cognitiveRoutes(root),
          ),
        ],
      ),
      StatefulShellBranch(
        routes: [
          GoRoute(
            path: '/customer/orders',
            builder: (_, _) => const OrdersScreen(),
            routes: [
              GoRoute(
                path: ':orderId',
                parentNavigatorKey: root,
                builder: (_, state) => OrderDetailScreen(
                  orderId: state.pathParameters['orderId']!,
                  justPlaced: state.uri.queryParameters['placed'] == '1',
                ),
              ),
            ],
          ),
        ],
      ),
      StatefulShellBranch(
        routes: [
          GoRoute(
            path: '/customer/profile',
            builder: (_, _) => const CustomerProfileScreen(),
          ),
        ],
      ),
    ],
  ),
];
