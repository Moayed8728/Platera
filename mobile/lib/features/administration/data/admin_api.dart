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

/// One page of a Java list, with the total number of matching rows.
class AdminPage<T> {
  const AdminPage(this.items, {this.hasMore = false});

  factory AdminPage.fromJson(
    Map<String, Object?> json,
    T Function(Map<String, Object?>) parse,
  ) {
    final items = json['items'];
    final page = json['page'];
    final size = json['size'];
    final total = json['total'];
    if (items is! List || page is! int || size is! int || total is! int) {
      throw const FormatException('Unexpected page');
    }
    return AdminPage([
      for (final item in items) parse((item as Map).cast<String, Object?>()),
    ], hasMore: items.isNotEmpty && (page + 1) * size < total);
  }

  final List<T> items;
  final bool hasMore;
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
    required this.id,
    required this.action,
    required this.subjectId,
    required this.actorEmail,
    required this.reason,
    required this.occurredAt,
  });

  factory AuditEntry.fromJson(Map<String, Object?> json) => AuditEntry(
    id: json['id']! as String,
    action: json['action']! as String,
    subjectId: json['subjectId']! as String,
    actorEmail: json['actorEmail']! as String,
    reason: json['reason']! as String,
    occurredAt: DateTime.parse(json['occurredAt']! as String),
  );

  final String id;

  /// MERCHANT_APPROVED, MERCHANT_REJECTED, LISTING_HIDDEN, LISTING_SHOWN,
  /// ACCOUNT_DISABLED or ACCOUNT_ENABLED.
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

/// One account with its last merchant decision, when there is one.
class AdminUserDetail {
  const AdminUserDetail({
    required this.user,
    required this.hasPassword,
    this.decisionReason,
    this.decidedAt,
  });

  factory AdminUserDetail.fromJson(Map<String, Object?> json) =>
      AdminUserDetail(
        user: AdminUser.fromJson(json),
        hasPassword: json['hasPassword']! as bool,
        decisionReason: json['merchantDecisionReason'] as String?,
        decidedAt: json['merchantDecidedAt'] is String
            ? DateTime.parse(json['merchantDecidedAt']! as String)
            : null,
      );

  final AdminUser user;
  final bool hasPassword;
  final String? decisionReason;
  final DateTime? decidedAt;
}

class AdminOverview {
  const AdminOverview(this.counts);

  /// A missing figure is an error, never a zero.
  factory AdminOverview.fromJson(Map<String, Object?> json) => AdminOverview({
    for (final key in keys)
      key: switch (json[key]) {
        final int count => count,
        _ => throw const AdminFailure('INVALID_RESPONSE'),
      },
  });

  /// `listingsAvailable` is what customers can buy now.
  static const keys = [
    'customers',
    'merchantsApproved',
    'merchantsPending',
    'merchantsRejected',
    'admins',
    'disabledAccounts',
    'listingsVisible',
    'listingsHidden',
    'storesActive',
    'listingsAvailable',
  ];

  final Map<String, int> counts;
  int operator [](String key) => counts[key]!;
}

/// Platform-wide order counts. [placed] includes orders cancelled later.
class AdminStatistics {
  const AdminStatistics({required this.placed, required this.collected});

  /// Missing figures are an error, never a zero.
  factory AdminStatistics.fromJson(Map<String, Object?> json) =>
      AdminStatistics(
        placed: json['ordersPlaced']! as int,
        collected: json['ordersCollected']! as int,
      );

  final int placed;
  final int collected;
}

final adminApiProvider = Provider<AdminApi>(
  (ref) => DioAdminApi(ref.watch(apiClientProvider)),
);

/// Administrator operations. Java checks the ADMIN role on every call.
abstract interface class AdminApi {
  Future<AdminOverview> overview();
  Future<AdminStatistics> statistics();
  Future<AdminPage<MerchantApplication>> merchants(
    MerchantApproval approval, {
    int page = 0,
  });
  Future<void> decideMerchant(
    String id, {
    required bool approve,
    required String reason,
  });

  /// [hidden] null lists every listing.
  Future<AdminPage<ModeratedListing>> listings({bool? hidden, int page = 0});
  Future<void> moderateListing(
    String id, {
    required bool hide,
    required String reason,
  });
  Future<AdminPage<AuditEntry>> audit({int page = 0});

  /// Newest accounts first. [query] matches part of the email; [role] null
  /// lists every role; [active] null lists active and disabled accounts.
  Future<AdminPage<AdminUser>> users({
    String query = '',
    UserRole? role,
    bool? active,
    int page = 0,
  });
  Future<AdminUserDetail> user(String id);

  /// Disabling also signs the account out everywhere.
  Future<AdminUserDetail> setUserActive(
    String id, {
    required bool active,
    required String reason,
  });
}

class DioAdminApi implements AdminApi {
  const DioAdminApi(this._client);
  final Dio _client;
  static const _pageSize = 50;

  @override
  Future<AdminOverview> overview() async => AdminOverview.fromJson(
    await _map(() => _client.get<Object?>('/api/v1/admin/overview')),
  );

  @override
  Future<AdminStatistics> statistics() async => AdminStatistics.fromJson(
    await _map(() => _client.get<Object?>('/api/v1/admin/statistics')),
  );

  @override
  Future<AdminPage<MerchantApplication>> merchants(
    MerchantApproval approval, {
    int page = 0,
  }) async => AdminPage.fromJson(
    await _map(
      () => _client.get<Object?>(
        '/api/v1/admin/merchants',
        queryParameters: {
          'approval': approval.apiValue,
          'page': page,
          'size': _pageSize,
        },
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
  Future<AdminPage<ModeratedListing>> listings({
    bool? hidden,
    int page = 0,
  }) async => AdminPage.fromJson(
    await _map(
      () => _client.get<Object?>(
        '/api/v1/admin/listings',
        queryParameters: {
          'page': page,
          'size': _pageSize,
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
  Future<AdminPage<AuditEntry>> audit({int page = 0}) async =>
      AdminPage.fromJson(
        await _map(
          () => _client.get<Object?>(
            '/api/v1/admin/audit',
            queryParameters: {'page': page, 'size': _pageSize},
          ),
        ),
        AuditEntry.fromJson,
      );

  @override
  Future<AdminPage<AdminUser>> users({
    String query = '',
    UserRole? role,
    bool? active,
    int page = 0,
  }) async => AdminPage.fromJson(
    await _map(
      () => _client.get<Object?>(
        '/api/v1/admin/users',
        queryParameters: {
          'page': page,
          'size': _pageSize,
          if (query.trim().isNotEmpty) 'q': query.trim(),
          if (role != null) 'role': role.apiValue,
          if (active != null) 'status': active ? 'ACTIVE' : 'DISABLED',
        },
      ),
    ),
    AdminUser.fromJson,
  );

  @override
  Future<AdminUserDetail> user(String id) async => AdminUserDetail.fromJson(
    await _map(() => _client.get<Object?>('/api/v1/admin/users/$id')),
  );

  @override
  Future<AdminUserDetail> setUserActive(
    String id, {
    required bool active,
    required String reason,
  }) async => AdminUserDetail.fromJson(
    await _map(
      () => _client.patch<Object?>(
        '/api/v1/admin/users/$id/status',
        data: {'status': active ? 'ACTIVE' : 'DISABLED', 'reason': reason},
      ),
    ),
  );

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
