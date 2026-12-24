import 'package:flutter/material.dart';
import 'package:platera/core/theme/app_theme.dart';
import 'package:platera/core/widgets/component_gallery.dart';

/// Run with `flutter run -d chrome -t tool/shared_component_gallery.dart`.
void main() {
  runApp(
    MaterialApp(
      title: 'PLATERA component gallery',
      debugShowCheckedModeBanner: false,
      theme: appTheme(),
      home: const SharedComponentGallery(),
    ),
  );
}
