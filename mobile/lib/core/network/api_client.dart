import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../config/api_config.dart';

final apiClientProvider = Provider<Dio>((ref) {
  final client = Dio(
    BaseOptions(
      baseUrl: apiBaseUrl().toString(),
      connectTimeout: const Duration(seconds: 4),
      receiveTimeout: const Duration(seconds: 5),
      followRedirects: false,
    ),
  );
  ref.onDispose(() => client.close(force: true));
  return client;
});

final apiReadinessProvider = FutureProvider.autoDispose<bool>((ref) async {
  final result = await ref
      .watch(apiClientProvider)
      .get<Map<String, dynamic>>(
        '/api/v1/health/ready',
        options: Options(
          validateStatus: (status) => status == 200 || status == 503,
        ),
      );
  return result.statusCode == 200 && result.data?['status'] == 'up';
});
