import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../../../core/session/session.dart';

/// A rejected sign-in or registration, using the backend's stable problem codes.
class AuthFailure implements Exception {
  const AuthFailure(this.code, {this.fields = const []});

  /// For example INVALID_CREDENTIALS, EMAIL_UNAVAILABLE, VALIDATION_FAILED,
  /// ACCOUNT_DISABLED, PASSWORD_TOO_LONG, TOO_MANY_ATTEMPTS, or NETWORK when
  /// Java is unreachable.
  final String code;
  final List<String> fields;
}

class SignedIn {
  const SignedIn({required this.accessToken, required this.profile});
  final String accessToken;
  final AccountProfile profile;
}

final authApiProvider = Provider<AuthApi>(
  (ref) => DioAuthApi(ref.watch(apiClientProvider)),
);

abstract interface class AuthApi {
  /// Creates a customer, or with [storeOwner] a merchant awaiting approval.
  Future<AccountProfile> register(
    String email,
    String password, {
    bool storeOwner = false,
  });
  Future<SignedIn> signIn(String email, String password);

  /// Changes the signed-in user's password. Fails with
  /// CURRENT_PASSWORD_INCORRECT, PASSWORD_UNCHANGED, PASSWORD_TOO_LONG,
  /// VALIDATION_FAILED or TOO_MANY_ATTEMPTS.
  Future<void> changePassword(String currentPassword, String newPassword);

  /// Saves the signed-in user's display name; null clears it.
  Future<AccountProfile> updateDisplayName(String? displayName);
}

class DioAuthApi implements AuthApi {
  const DioAuthApi(this._client);
  final Dio _client;

  static final _public = Options(extra: {skipAuthExtra: true});

  @override
  Future<AccountProfile> register(
    String email,
    String password, {
    bool storeOwner = false,
  }) async {
    final response = await _send(
      () => _client.post<Object?>(
        storeOwner ? '/api/v1/auth/register/merchant' : '/api/v1/auth/register',
        data: {'email': email, 'password': password},
        options: _public,
      ),
    );
    return AccountProfile.fromJson(response.data);
  }

  @override
  Future<SignedIn> signIn(String email, String password) async {
    final response = await _send(
      () => _client.post<Object?>(
        '/api/v1/auth/login',
        data: {'email': email, 'password': password},
        options: _public,
      ),
    );
    final body = response.data;
    if (body is! Map ||
        body['accessToken'] is! String ||
        body['tokenType'] != 'Bearer') {
      throw const FormatException('Unexpected session response');
    }
    return SignedIn(
      accessToken: body['accessToken'] as String,
      profile: AccountProfile.fromJson(body['profile']),
    );
  }

  @override
  Future<void> changePassword(
    String currentPassword,
    String newPassword,
  ) async {
    await _send(
      () => _client.post<Object?>(
        '/api/v1/users/me/password',
        data: {'currentPassword': currentPassword, 'newPassword': newPassword},
      ),
    );
  }

  @override
  Future<AccountProfile> updateDisplayName(String? displayName) async {
    final response = await _send(
      () => _client.patch<Object?>(
        '/api/v1/users/me',
        data: {'displayName': displayName},
      ),
    );
    return AccountProfile.fromJson(response.data);
  }

  static Future<Response<Object?>> _send(
    Future<Response<Object?>> Function() request,
  ) async {
    try {
      return await request();
    } on DioException catch (failure) {
      final body = failure.response?.data;
      if (body is Map && body['code'] is String) {
        final fields = body['fields'];
        throw AuthFailure(
          body['code'] as String,
          fields: fields is List ? fields.whereType<String>().toList() : [],
        );
      }
      throw AuthFailure(failure.response == null ? 'NETWORK' : 'UNKNOWN');
    }
  }
}
