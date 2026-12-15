/// Candidate handoff only. Java revalidates identity, store, price, expiry and stock.
/// This DTO neither persists a cart nor reserves inventory.
class BasketCandidate {
  BasketCandidate({
    required this.storeId,
    required List<({String listingId, int packages})> items,
    required this.total,
  }) : items = List.unmodifiable(items) {
    final uuid = RegExp(
      r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$',
    );
    if (!uuid.hasMatch(storeId) ||
        items.isEmpty ||
        items.length > 100 ||
        items.map((item) => item.listingId).toSet().length != items.length ||
        items.any(
          (item) =>
              !uuid.hasMatch(item.listingId) ||
              item.packages < 1 ||
              item.packages > 2147483647,
        ) ||
        !RegExp(r'^(0|[1-9][0-9]{0,9})\.[0-9]{2}$').hasMatch(total)) {
      throw const FormatException('Invalid basket candidate.');
    }
  }

  factory BasketCandidate.fromJson(Map<String, dynamic> json) {
    try {
      return BasketCandidate(
        storeId: json['storeId'] as String,
        items: (json['items'] as List<dynamic>).map((value) {
          final item = value as Map<String, dynamic>;
          return (
            listingId: item['listingId'] as String,
            packages: item['packages'] as int,
          );
        }).toList(),
        total: json['total'] as String,
      );
    } on TypeError {
      throw const FormatException('Invalid basket candidate.');
    }
  }

  final String storeId;
  final List<({String listingId, int packages})> items;
  final String total;

  Map<String, dynamic> toJson() => {
    'storeId': storeId,
    'items': items
        .map((item) => {'listingId': item.listingId, 'packages': item.packages})
        .toList(),
    'total': total,
  };
}
