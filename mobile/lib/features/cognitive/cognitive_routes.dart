import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../marketplace/presentation/marketplace_discovery.dart';
import 'presentation/basket_review_screen.dart';
import 'presentation/camera_screen.dart';
import 'presentation/conversation_screen.dart';
import 'presentation/pantry_screen.dart';
import 'presentation/personalization_screen.dart';
import 'presentation/plan_screen.dart';
import 'presentation/planner_screen.dart';
import 'presentation/result_screen.dart';
import 'presentation/saved_plans_screen.dart';

/// Children of the Meals destination, opened above the shell.
List<RouteBase> cognitiveRoutes(GlobalKey<NavigatorState> root) => [
  for (final (path, build) in <(String, Widget Function(GoRouterState))>[
    (
      'result/:index',
      (state) => ResultScreen(
        index: int.tryParse(state.pathParameters['index']!) ?? -1,
      ),
    ),
    ('what-if', (_) => const WhatIfScreen()),
    ('basket', (_) => const BasketReviewScreen()),
    ('conversation', (_) => const ConversationScreen()),
    ('pantry', (_) => const PantryScreen()),
    ('camera', (_) => const CameraScreen()),
    (
      'planner',
      (state) => PlannerScreen(
        seed: switch (state.extra) {
          final PlannerSeed seed => seed,
          RememberedNeeds(:final seed) => seed,
          _ => null,
        },
        remembered: state.extra is RememberedNeeds,
      ),
    ),
    ('plans', (_) => const SavedPlansScreen()),
    ('plan', (_) => const PlanScreen()),
    ('personalization', (_) => const PersonalizationScreen()),
    (
      'ready',
      (_) => Scaffold(
        appBar: AppBar(title: const Text('Ready meals')),
        body: const MarketplaceDiscovery(initialCategory: 'Restaurant'),
      ),
    ),
  ])
    GoRoute(
      path: path,
      parentNavigatorKey: root,
      builder: (_, state) => build(state),
    ),
];
