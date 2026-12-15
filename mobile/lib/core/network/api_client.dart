import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../config/api_config.dart';
import '../session/session.dart';

/// Set `extra: {skipAuthExtra: true}` on requests that must not carry the
/// stored token, such as sign-in and registration.
const skipAuthExtra = 'platera.skipAuth';

final apiClientProvider = Provider<Dio>((ref) {
  final client = Dio(
    BaseOptions(
      baseUrl: apiBaseUrl().toString(),
      connectTimeout: const Duration(seconds: 4),
      receiveTimeout: const Duration(seconds: 5),
      followRedirects: false,
    ),
  );
  client.interceptors.add(
    InterceptorsWrapper(
      onRequest: (options, handler) async {
        if (options.extra[skipAuthExtra] != true &&
            !options.headers.containsKey('Authorization')) {
          final token = await ref.read(tokenStoreProvider).read();
          if (token != null) options.headers['Authorization'] = 'Bearer $token';
        }
        handler.next(options);
      },
      onError: (failure, handler) {
        final rejected = failure.response?.statusCode == 401;
        final sentToken =
            failure.requestOptions.extra[skipAuthExtra] != true &&
            failure.requestOptions.headers.containsKey('Authorization');
        if (rejected && sentToken) {
          ref.read(sessionProvider.notifier).expire();
        }
        handler.next(failure);
      },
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
          extra: {skipAuthExtra: true},
          validateStatus: (status) => status == 200 || status == 503,
        ),
      );
  return result.statusCode == 200 && result.data?['status'] == 'up';
});
