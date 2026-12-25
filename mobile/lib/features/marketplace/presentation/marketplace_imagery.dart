import 'package:flutter/material.dart';

const marketplaceCategories = <String, String>{
  'Supermarket': 'grocery',
  'Produce': 'produce',
  'Bakery': 'bakery',
  'Restaurant': 'meals',
  'Meat and poultry': 'butcher',
  'Seafood': 'seafood',
  'Convenience': 'snacks',
  'Café': 'cafe',
};

String? storeCategory(String? description) {
  for (final category in marketplaceCategories.keys) {
    if (description?.startsWith('$category · PLATERA demonstration') ?? false) {
      return category;
    }
  }
  return null;
}

ImageProvider<Object>? marketplacePhoto(String? category) {
  final asset = marketplaceCategories[category];
  return asset == null ? null : AssetImage('assets/marketplace/$asset.webp');
}

const marketHeroPhoto = AssetImage('assets/marketplace/market.webp');
