import 'dart:async';
import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../network/api_client.dart';

enum UserRole {
  customer('CUSTOMER', '/customer'),
  merchant('MERCHANT', '/merchant'),
  admin('ADMIN', '/admin');

  const UserRole(this.apiValue, this.home);
  final String apiValue;
  final String home;

  static UserRole fromApi(String value) =>
      UserRole.values.singleWhere((role) => role.apiValue == value);
}

/// Approval of a merchant account by an administrator.
enum MerchantApproval {
  pending('PENDING'),
  approved('APPROVED'),
  rejected('REJECTED');

  const MerchantApproval(this.apiValue);
  final String apiValue;

  static MerchantApproval fromApi(String value) =>
      MerchantApproval.values.singleWhere((state) => state.apiValue == value);
}

/// Profile returned by Java. The role is decided by the backend, never by the app.
class AccountProfile {
  const AccountProfile({
    required this.id,
    required this.email,
    required this.role,
    this.merchantApproval,
    this.displayName,
  });

  factory AccountProfile.fromJson(Object? json) {
    if (json is! Map ||
        json['id'] is! String ||
        json['email'] is! String ||
        json['role'] is! String ||
        json['displayName'] is! String?) {
      throw const FormatException('Unexpected profile response');
    }
    final approval = json['merchantApproval'];
    try {
      return AccountProfile(
        id: json['id'] as String,
        email: json['email'] as String,
        role: UserRole.fromApi(json['role'] as String),
        merchantApproval: approval is String
            ? MerchantApproval.fromApi(approval)
            : null,
        displayName: json['displayName'] as String?,
      );
    } on StateError {
      throw const FormatException('Unknown role or approval');
    }
  }

  final String id;
  final String email;
  final UserRole role;

  /// Present only for merchants.
  final MerchantApproval? merchantApproval;

  /// Name the user chose, or null when none is set.
  final String? displayName;

  /// Merchant tools are shown only to approved merchants; Java enforces the same rule.
  bool get isApprovedMerchant =>
      role == UserRole.merchant &&
      merchantApproval == MerchantApproval.approved;
}

enum SessionStatus {
  restoring,
  signedOut,
  signedIn,

  /// A saved sign-in exists, but Java could not be asked about it.
  unreachable,
}

class SessionState {
  const SessionState._(this.status, this.profile);

  const SessionState.restoring() : this._(SessionStatus.restoring, null);
  const SessionState.signedOut() : this._(SessionStatus.signedOut, null);
  const SessionState.unreachable() : this._(SessionStatus.unreachable, null);
  const SessionState.signedIn(AccountProfile profile)
    : this._(SessionStatus.signedIn, profile);

  final SessionStatus status;
  final AccountProfile? profile;

  UserRole? get role => profile?.role;
}

final sessionProvider = NotifierProvider<SessionController, SessionState>(
  SessionController.new,
);

/// Owns the signed-in state. The access token lives only in [TokenStore];
/// the profile is always recovered from Java.
class SessionController extends Notifier<SessionState> {
  Timer? _expiry;

  @override
  SessionState build() {
    ref.onDispose(() => _expiry?.cancel());
    Future.microtask(_restore);
    return const SessionState.restoring();
  }

  Future<void> _restore() async {
    final store = ref.read(tokenStoreProvider);
    final String? token;
    try {
      token = await store.read();
    } on PlatformException {
      // The device's Keystore can lose its key. Ask for a new sign-in.
      await _forget(store);
      if (ref.mounted) state = const SessionState.signedOut();
      return;
    }
    if (!ref.mounted) return;
    if (token == null || _isExpired(token)) {
      if (token != null) await _forget(store);
      if (ref.mounted) state = const SessionState.signedOut();
      return;
    }
    try {
      final profile = await ref.read(profileFetcherProvider)(token);
      if (!ref.mounted) return;
      _scheduleExpiry(token);
      state = SessionState.signedIn(profile);
    } on DioException catch (failure) {
      final status = failure.response?.statusCode;
      final rejected = status == 401 || status == 403;
      if (rejected) await _forget(store);
      if (ref.mounted) {
        state = rejected
            ? const SessionState.signedOut()
            : const SessionState.unreachable();
      }
    } on FormatException {
      await _forget(store);
      if (ref.mounted) state = const SessionState.signedOut();
    }
  }

  /// Asks Java again after [SessionStatus.unreachable].
  Future<void> retry() async {
    if (state.status != SessionStatus.unreachable) return;
    state = const SessionState.restoring();
    await _restore();
  }

  /// A storage error must not stop the customer from reaching sign-in.
  static Future<void> _forget(TokenStore store) async {
    try {
      await store.clear();
    } on PlatformException {
      // Nothing readable is left to remove.
    }
  }

  /// Called after a successful login with the token and profile from Java.
  /// Throws [FormatException] when this device can't keep the token.
  Future<void> signIn(String token, AccountProfile profile) async {
    try {
      await ref.read(tokenStoreProvider).write(token);
    } on PlatformException {
      throw const FormatException('Secure storage is unavailable');
    }
    _scheduleExpiry(token);
    state = SessionState.signedIn(profile);
  }

  /// Shows a profile Java returned after the user edited it.
  void profileChanged(AccountProfile profile) {
    if (state.profile?.id == profile.id) state = SessionState.signedIn(profile);
  }

  Future<void> signOut() async {
    _expiry?.cancel();
    state = const SessionState.signedOut();
    await _forget(ref.read(tokenStoreProvider));
  }

  /// The token expired or Java rejected it.
  Future<void> expire() async {
    if (state.status == SessionStatus.signedIn) await signOut();
  }

  void _scheduleExpiry(String token) {
    _expiry?.cancel();
    final expiresAt = _expiresAt(token);
    if (expiresAt == null) return;
    final remaining = expiresAt.difference(DateTime.now());
    _expiry = Timer(remaining.isNegative ? Duration.zero : remaining, expire);
  }

  static bool _isExpired(String token) {
    final expiresAt = _expiresAt(token);
    return expiresAt != null && !expiresAt.isAfter(DateTime.now());
  }

  /// Reads `exp` only to schedule a local sign-out. Java still verifies every token.
  static DateTime? _expiresAt(String token) {
    try {
      final parts = token.split('.');
      if (parts.length != 3) return null;
      final payload = jsonDecode(
        utf8.decode(base64Url.decode(base64Url.normalize(parts[1]))),
      );
      final exp = payload is Map ? payload['exp'] : null;
      return exp is int
          ? DateTime.fromMillisecondsSinceEpoch(exp * 1000, isUtc: true)
          : null;
    } on FormatException {
      return null;
    }
  }
}

/// Loads the current profile for a stored token. Overridden in tests.
final profileFetcherProvider =
    Provider<Future<AccountProfile> Function(String token)>((ref) {
      return (token) async {
        final response = await ref
            .read(apiClientProvider)
            .get<Object?>(
              '/api/v1/users/me',
              options: Options(
                headers: {'Authorization': 'Bearer $token'},
                extra: {skipAuthExtra: true},
              ),
            );
        return AccountProfile.fromJson(response.data);
      };
    });

final tokenStoreProvider = Provider<TokenStore>(
  (ref) => const SecureTokenStore(FlutterSecureStorage()),
);

abstract interface class TokenStore {
  Future<String?> read();
  Future<void> write(String token);
  Future<void> clear();
}

/// Keeps the access token in OS-protected storage (Keychain / Keystore).
class SecureTokenStore implements TokenStore {
  const SecureTokenStore(this._storage);

  static const _key = 'platera_access_token';
  final FlutterSecureStorage _storage;

  @override
  Future<String?> read() => _storage.read(key: _key);
  @override
  Future<void> write(String token) => _storage.write(key: _key, value: token);
  @override
  Future<void> clear() => _storage.delete(key: _key);
}
