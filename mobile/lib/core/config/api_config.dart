import 'package:flutter/foundation.dart';

/// Whether this build was given a usable server address.
bool get apiConfigured {
  try {
    apiBaseUrl();
    return true;
  } on StateError {
    return false;
  }
}

Uri apiBaseUrl() {
  const configured = String.fromEnvironment('PLATERA_API_BASE_URL');
  final fallback = !kIsWeb && defaultTargetPlatform == TargetPlatform.android
      ? 'http://10.0.2.2:8080'
      : 'http://127.0.0.1:8080';
  final url = Uri.tryParse(
    configured.isEmpty && kDebugMode ? fallback : configured,
  );
  final allowedScheme =
      url?.scheme == 'https' || (kDebugMode && url?.scheme == 'http');
  if (url == null ||
      !allowedScheme ||
      !url.hasAuthority ||
      url.host.isEmpty ||
      url.userInfo.isNotEmpty ||
      url.hasQuery ||
      url.hasFragment ||
      (url.path.isNotEmpty && url.path != '/')) {
    throw StateError(
      'Set PLATERA_API_BASE_URL to the Java API origin. HTTPS is required in release and profile builds.',
    );
  }
  return url;
}
