import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/config/api_config.dart';
import 'core/routing/app_router.dart';
import 'core/theme/app_theme.dart';
import 'core/widgets/shared_widgets.dart';

void main() => runApp(
  apiConfigured
      ? const ProviderScope(child: PlateraApp())
      : const MisconfiguredApp(),
);

/// Shown when a release was built without its HTTPS server address. Nothing
/// can work, so it says so instead of failing on the first request.
class MisconfiguredApp extends StatelessWidget {
  const MisconfiguredApp({super.key});

  @override
  Widget build(BuildContext context) => MaterialApp(
    title: 'PLATERA',
    theme: appTheme(),
    debugShowCheckedModeBanner: false,
    home: const Scaffold(
      body: SafeArea(
        child: EmptyState(
          icon: Icons.link_off,
          title: 'This copy of PLATERA can\'t connect',
          message:
              'It was built without a server address. Ask the PLATERA team '
              'for a new copy.',
        ),
      ),
    ),
  );
}

class PlateraApp extends ConsumerWidget {
  const PlateraApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return MaterialApp.router(
      title: 'PLATERA',
      theme: appTheme(),
      routerConfig: ref.watch(routerProvider),
      debugShowCheckedModeBanner: false,
    );
  }
}
