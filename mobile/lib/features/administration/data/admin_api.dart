import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/network/api_client.dart';
import '../../../core/session/session.dart';

/// A rejected administrator request, using the backend's stable problem codes
/// (ALREADY_DECIDED, MODERATION_UNCHANGED, ...), or NETWORK / UNKNOWN.
class AdminFailure implements Exception {
  const AdminFailure(this.code);
  final String code;
}

class MerchantApplication {
  const MerchantApplication({
    required this.id,
    required this.email,
    required this.approval,
    required this.registeredAt,
    this.decisionReason,
  });

  factory MerchantApplication.fromJson(Map<String, Object?> json) =>
      MerchantApplication(
        id: json['id']! as String,
        email: json['email']! as String,
        approval: MerchantApproval.fromApi(json['approval']! as String),
        registeredAt: DateTime.parse(json['registeredAt']! as String),
        decisionReason: json['decisionReason'] as String?,
      );

  final String id;
  final String email;
  final MerchantApproval approval;
  final DateTime registeredAt;
  final String? decisionReason;
}

class ModeratedListing {
  const ModeratedListing({
    required this.id,
    required this.productName,
    required this.storeName,
    required this.merchantEmail,
    required this.price,
    required this.expiresAt,
    required this.merchantActive,
    required this.hidden,
  });

  factory ModeratedListing.fromJson(Map<String, Object?> json) =>
      ModeratedListing(
        id: json['id']! as String,
        productName: json['productName']! as String,
        storeName: json['storeName']! as String,
        merchantEmail: json['merchantEmail']! as String,
        price: json['discountedPrice']! as String,
        expiresAt: DateTime.parse(json['expiresAt']! as String),
        merchantActive: json['merchantActive']! as bool,
        hidden: json['moderation'] == 'HIDDEN',
      );

  final String id;
  final String productName;
  final String storeName;
  final String merchantEmail;

  /// Contract Money, for example "9.00"; shown as-is, never rounded.
  final String price;
  final DateTime expiresAt;
  final bool merchantActive;
  final bool hidden;
}

class AuditEntry {
  const AuditEntry({
    required this.action,
    required this.subjectId,
    required this.actorEmail,
    required this.reason,
    required this.occurredAt,
  });

  factory AuditEntry.fromJson(Map<String, Object?> json) => AuditEntry(
    action: json['action']! as String,
    subjectId: json['subjectId']! as String,
    actorEmail: json['actorEmail']! as String,
    reason: json['reason']! as String,
    occurredAt: DateTime.parse(json['occurredAt']! as String),
  );

  /// MERCHANT_APPROVED, MERCHANT_REJECTED, LISTING_HIDDEN or LISTING_SHOWN.
  final String action;
  final String subjectId;
  final String actorEmail;
  final String reason;
  final DateTime occurredAt;
}

/// One account in the administrator directory. Java never sends password
/// hashes or tokens.
class AdminUser {
  const AdminUser({
    required this.id,
    required this.email,
    required this.role,
    required this.active,
    required this.createdAt,
    this.merchantApproval,
  });

  factory AdminUser.fromJson(Map<String, Object?> json) => AdminUser(
    id: json['id']! as String,
    email: json['email']! as String,
    role: UserRole.fromApi(json['role']! as String),
    active: json['status'] == 'ACTIVE',
    createdAt: DateTime.parse(json['createdAt']! as String),
    merchantApproval: json['merchantApproval'] is String
        ? MerchantApproval.fromApi(json['merchantApproval']! as String)
        : null,
  );

  final String id;
  final String email;
  final UserRole role;
  final bool active;
  final DateTime createdAt;

  /// Only for merchants.
  final MerchantApproval? merchantApproval;
}

class AdminOverview {
  const AdminOverview(this.counts);

  factory AdminOverview.fromJson(Map<String, Object?> json) => AdminOverview({
    for (final entry in json.entries)
      if (entry.value is num) entry.key: (entry.value! as num).toInt(),
  });

  /// customers, merchantsApproved, merchantsPending, merchantsRejected,
  /// admins, disabledAccounts, listingsVisible, listingsHidden.
  final Map<String, int> counts;
  int operator [](String key) => counts[key] ?? 0;
}

final adminApiProvider = Provider<AdminApi>(
  (ref) => DioAdminApi(ref.watch(apiClientProvider)),
);

/// Administrator operations. Java checks the ADMIN role on every call.
abstract interface class AdminApi {
  Future<AdminOverview> overview();
  Future<List<MerchantApplication>> merchants(MerchantApproval approval);
  Future<void> decideMerchant(
    String id, {
    required bool approve,
    required String reason,
  });

  /// [hidden] null lists every listing.
  Future<List<ModeratedListing>> listings({bool? hidden});
  Future<void> moderateListing(
    String id, {
    required bool hide,
    required String reason,
  });
  Future<List<AuditEntry>> audit();

  /// Newest accounts first. [query] matches part of the email; [role] null
  /// lists every role.
  Future<List<AdminUser>> users({String query = '', UserRole? role});
}

class DioAdminApi implements AdminApi {
  const DioAdminApi(this._client);
  final Dio _client;

  @override
  Future<AdminOverview> overview() async => AdminOverview.fromJson(
    await _map(() => _client.get<Object?>('/api/v1/admin/overview')),
  );

  @override
  Future<List<MerchantApplication>> merchants(
    MerchantApproval approval,
  ) async => _items(
    await _map(
      () => _client.get<Object?>(
        '/api/v1/admin/merchants',
        queryParameters: {'approval': approval.apiValue, 'size': 100},
      ),
    ),
    MerchantApplication.fromJson,
  );

  @override
  Future<void> decideMerchant(
    String id, {
    required bool approve,
    required String reason,
  }) => _map(
    () => _client.patch<Object?>(
      '/api/v1/admin/merchants/$id/approval',
      data: {'status': approve ? 'APPROVED' : 'REJECTED', 'reason': reason},
    ),
  );

  @override
  Future<List<ModeratedListing>> listings({bool? hidden}) async => _items(
    await _map(
      () => _client.get<Object?>(
        '/api/v1/admin/listings',
        queryParameters: {
          'size': 100,
          if (hidden != null) 'moderation': hidden ? 'HIDDEN' : 'VISIBLE',
        },
      ),
    ),
    ModeratedListing.fromJson,
  );

  @override
  Future<void> moderateListing(
    String id, {
    required bool hide,
    required String reason,
  }) => _map(
    () => _client.patch<Object?>(
      '/api/v1/admin/listings/$id/moderation',
      data: {'status': hide ? 'HIDDEN' : 'VISIBLE', 'reason': reason},
    ),
  );

  @override
  Future<List<AuditEntry>> audit() async => _items(
    await _map(
      () => _client.get<Object?>(
        '/api/v1/admin/audit',
        queryParameters: {'size': 100},
      ),
    ),
    AuditEntry.fromJson,
  );

  @override
  Future<List<AdminUser>> users({String query = '', UserRole? role}) async =>
      _items(
        await _map(
          () => _client.get<Object?>(
            '/api/v1/admin/users',
            queryParameters: {
              'size': 100,
              if (query.trim().isNotEmpty) 'q': query.trim(),
              if (role != null) 'role': role.apiValue,
            },
          ),
        ),
        AdminUser.fromJson,
      );

  static List<T> _items<T>(
    Map<String, Object?> page,
    T Function(Map<String, Object?>) parse,
  ) {
    final items = page['items'];
    if (items is! List) throw const FormatException('Unexpected page');
    return [
      for (final item in items) parse((item as Map).cast<String, Object?>()),
    ];
  }

  static Future<Map<String, Object?>> _map(
    Future<Response<Object?>> Function() request,
  ) async {
    try {
      final body = (await request()).data;
      return body is Map ? body.cast<String, Object?>() : const {};
    } on DioException catch (failure) {
      final body = failure.response?.data;
      if (body is Map && body['code'] is String) {
        throw AdminFailure(body['code'] as String);
      }
      throw AdminFailure(failure.response == null ? 'NETWORK' : 'UNKNOWN');
    }
  }
}
