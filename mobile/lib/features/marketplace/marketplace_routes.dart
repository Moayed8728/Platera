import 'package:go_router/go_router.dart';

import 'presentation/marketplace_screens.dart';

List<RouteBase> marketplaceRoutes() => [
  GoRoute(
    path: '/customer',
    builder: (_, _) => const MarketplaceHomeScreen(),
    routes: [
      GoRoute(
        path: 'stores/:storeId/listings',
        builder: (_, state) => MarketplaceListingsScreen(
          storeId: state.pathParameters['storeId']!,
        ),
      ),
      GoRoute(
        path: 'listings/:listingId',
        builder: (_, state) => MarketplaceListingDetailScreen(
          listingId: state.pathParameters['listingId']!,
        ),
      ),
    ],
  ),
];
