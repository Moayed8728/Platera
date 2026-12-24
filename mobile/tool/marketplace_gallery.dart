import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:platera/core/theme/app_theme.dart';
import 'package:platera/features/marketplace/data/marketplace_repository.dart';
import 'package:platera/features/marketplace/presentation/marketplace_screens.dart';

const _showListings = bool.fromEnvironment('PLATERA_PREVIEW_LISTINGS');

void main() {
  runApp(
    ProviderScope(
      overrides: [
        marketplaceRepositoryProvider.overrideWithValue(
          SyntheticMarketplaceRepository(),
        ),
      ],
      child: MaterialApp(
        title: 'PLATERA Marketplace Preview',
        theme: appTheme(),
        home: _showListings
            ? const MarketplaceListingsScreen(
                storeId: '11111111-1111-4111-8111-111111111111',
              )
            : const MarketplaceHomeScreen(),
      ),
    ),
  );
}
