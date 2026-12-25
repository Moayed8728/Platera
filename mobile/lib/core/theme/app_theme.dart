import 'package:flutter/material.dart';

abstract final class AppSpacing {
  static const double extraSmall = 4;
  static const double small = 8;
  static const double regular = 12;
  static const double medium = 16;
  static const double large = 24;
  static const double extraLarge = 32;
}

abstract final class AppRadius {
  static const double small = 8;
  static const double input = 12;
  static const double card = 16;
  static const double pill = 999;
}

/// Semantic aliases over Material 3's generated color roles.
extension AppSemanticColorScheme on ColorScheme {
  Color get success => primary;
  Color get onSuccess => onPrimary;
  Color get successContainer => primaryContainer;
  Color get onSuccessContainer => onPrimaryContainer;
  Color get warning => tertiary;
  Color get onWarning => onTertiary;
  Color get warningContainer => tertiaryContainer;
  Color get onWarningContainer => onTertiaryContainer;
}

ThemeData appTheme() {
  final colors = ColorScheme.fromSeed(seedColor: const Color(0xFF206047))
      .copyWith(
        primary: const Color(0xFF206047),
        surface: const Color(0xFFFAF8F2),
        surfaceContainerLow: const Color(0xFFFFFDFA),
        tertiaryContainer: const Color(0xFFFFD9AD),
      );
  final shape = RoundedRectangleBorder(
    borderRadius: BorderRadius.circular(AppRadius.card),
  );
  return ThemeData(
    colorScheme: colors,
    useMaterial3: true,
    cardTheme: CardThemeData(
      shape: shape,
      color: colors.surfaceContainerLow,
      elevation: 1,
      surfaceTintColor: Colors.transparent,
      clipBehavior: Clip.antiAlias,
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size(48, 48),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppRadius.small),
        ),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size(48, 48),
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppRadius.small),
        ),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      constraints: const BoxConstraints(minHeight: 56),
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(AppRadius.input),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(AppRadius.input),
        borderSide: BorderSide(color: colors.outlineVariant),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(AppRadius.input),
        borderSide: BorderSide(color: colors.primary, width: 2),
      ),
    ),
  );
}
