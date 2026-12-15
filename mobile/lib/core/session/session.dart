import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

enum UserRole {
  customer('CUSTOMER', '/customer'),
  merchant('MERCHANT', '/merchant'),
  admin('ADMIN', '/admin');

  const UserRole(this.apiValue, this.home);
  final String apiValue;
  final String home;
}

final sessionProvider = NotifierProvider<SessionController, UserRole?>(
  SessionController.new,
);

class SessionController extends Notifier<UserRole?> {
  @override
  UserRole? build() => null;

  void acceptVerifiedRole(String role) {
    state = UserRole.values.singleWhere((value) => value.apiValue == role);
  }

  Future<void> signOut() async {
    state = null;
    await ref.read(tokenStoreProvider).clear();
  }
}

final tokenStoreProvider = Provider<TokenStore>(
  (ref) => TokenStore(const FlutterSecureStorage()),
);

class TokenStore {
  const TokenStore(this._storage);

  static const _key = 'platera_access_token';
  final FlutterSecureStorage _storage;

  Future<String?> read() => _storage.read(key: _key);
  Future<void> write(String token) => _storage.write(key: _key, value: token);
  Future<void> clear() => _storage.delete(key: _key);
}
