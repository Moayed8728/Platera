import 'package:flutter/material.dart';

import '../data/merchant_api.dart';

/// Pickup and expiry times are shown and entered in Asia/Kuala_Lumpur, which
/// is UTC+8 all year (no daylight saving).
const _klOffset = Duration(hours: 8);

String klDateTime(DateTime instant) {
  final kl = instant.toUtc().add(_klOffset);
  String two(int n) => n.toString().padLeft(2, '0');
  return '${kl.year}-${two(kl.month)}-${two(kl.day)} '
      '${two(kl.hour)}:${two(kl.minute)}';
}

String klTime(DateTime instant) => klDateTime(instant).substring(11);

/// The instant for a wall-clock date and time in Kuala Lumpur.
DateTime fromKl(DateTime date, TimeOfDay time) => DateTime.utc(
  date.year,
  date.month,
  date.day,
  time.hour,
  time.minute,
).subtract(_klOffset);

/// Kuala Lumpur calendar date and time of an instant, for pickers.
(DateTime, TimeOfDay) toKl(DateTime instant) {
  final kl = instant.toUtc().add(_klOffset);
  return (
    DateTime(kl.year, kl.month, kl.day),
    TimeOfDay(hour: kl.hour, minute: kl.minute),
  );
}

String merchantMessage(Object? error) => switch (error) {
  MerchantFailure(code: 'NETWORK') =>
    'Can\'t reach PLATERA. Check your connection.',
  MerchantFailure(code: 'FORBIDDEN') =>
    'Your store account can\'t do this right now. It may need approval.',
  MerchantFailure(code: 'INVALID_PRICE') =>
    'The sale price must be above zero and below the original price.',
  MerchantFailure(code: 'EXPIRY_NOT_FUTURE') =>
    'Choose an expiry time in the future.',
  MerchantFailure(code: 'LISTING_EXPIRED') =>
    'This listing has expired. Set a new expiry before putting it on sale.',
  MerchantFailure(code: 'LISTING_EXISTS') =>
    'You already list this product with the same expiry.',
  MerchantFailure(code: 'STOCK_BELOW_RESERVED') =>
    'Stock can\'t go below the packages customers have already reserved.',
  MerchantFailure(code: 'PRODUCT_INACTIVE') =>
    'This product is turned off. Turn it on first.',
  MerchantFailure(code: 'PRODUCT_IN_USE') =>
    'This product is already listed, so its name, package and ingredient '
        'can\'t change. Create a new product instead.',
  MerchantFailure(code: 'UNKNOWN_INGREDIENT') =>
    'That ingredient isn\'t in the PLATERA catalog.',
  MerchantFailure(code: 'INVALID_PRODUCT') => 'Check the product details.',
  MerchantFailure(code: 'INVALID_STORE') => 'Check the store details.',
  MerchantFailure(code: 'PICKUP_NOT_FUTURE') =>
    'A pickup window must start in the future.',
  MerchantFailure(code: 'INVALID_PICKUP_WINDOW') =>
    'A pickup window must end after it starts.',
  MerchantFailure(code: 'PICKUP_EXISTS') =>
    'You already have a pickup window at that time.',
  MerchantFailure(code: 'PICKUP_BOOKED') =>
    'Customers booked this window, so its times can\'t change.',
  MerchantFailure(code: 'PICKUP_STARTED') =>
    'This pickup window has already started.',
  MerchantFailure(code: 'CAPACITY_BELOW_BOOKED') =>
    'Capacity can\'t go below the places customers have booked.',
  MerchantFailure(code: 'INVALID_TRANSITION') =>
    'This order has already moved on. Refresh to see its status.',
  MerchantFailure(code: 'RESERVATION_STATE_CONFLICT') =>
    'This order changed. Refresh to see its status.',
  MerchantFailure(code: 'VALIDATION_FAILED' || 'MALFORMED_REQUEST') =>
    'Some details are missing or invalid.',
  MerchantFailure(
    code: 'STORE_NOT_FOUND' ||
        'LISTING_NOT_FOUND' ||
        'PRODUCT_NOT_FOUND' ||
        'PICKUP_NOT_FOUND' ||
        'ORDER_NOT_FOUND',
  ) =>
    'This item no longer exists.',
  MerchantFailure(code: 'MERCHANT_UNAVAILABLE') =>
    'Store tools are temporarily unavailable. Try again shortly.',
  _ => 'Something went wrong. Please try again.',
};

/// Shows [action]'s failure as a snackbar; returns whether it succeeded.
Future<bool> runMerchantAction(
  BuildContext context,
  Future<void> Function() action, {
  String? success,
}) async {
  final messenger = ScaffoldMessenger.of(context);
  try {
    await action();
    if (success != null) {
      messenger.showSnackBar(SnackBar(content: Text(success)));
    }
    return true;
  } on Object catch (error) {
    messenger.showSnackBar(SnackBar(content: Text(merchantMessage(error))));
    return false;
  }
}

String? requiredText(String? value, {int max = 160}) {
  final text = value?.trim() ?? '';
  if (text.isEmpty) return 'Required';
  if (text.characters.length > max) return 'At most $max characters';
  return null;
}

String? optionalText(String? value, {int max = 500}) {
  final text = value?.trim() ?? '';
  if (text.characters.length > max) return 'At most $max characters';
  return null;
}

String? emptyToNull(String value) {
  final text = value.trim();
  return text.isEmpty ? null : text;
}

/// Accepts "9", "9.5" or "9.50" and returns contract money text ("9.50").
String? normalizeMoney(String value) {
  final match = RegExp(r'^(0|[1-9][0-9]{0,9})(\.([0-9]{1,2}))?$')
      .firstMatch(value.trim());
  if (match == null) return null;
  final cents = (match.group(3) ?? '').padRight(2, '0');
  final money = '${match.group(1)}.$cents';
  return money == '0.00' ? null : money;
}

int _cents(String money) => int.parse(money.replaceAll('.', ''));

String? moneyError(String? value) =>
    normalizeMoney(value ?? '') == null ? 'Enter an amount like 9.50' : null;

String? discountedError(String? discounted, String original) {
  final sale = normalizeMoney(discounted ?? '');
  final full = normalizeMoney(original);
  if (sale == null) return 'Enter an amount like 4.50';
  if (full != null && _cents(sale) >= _cents(full)) {
    return 'Must be below the original price';
  }
  return null;
}

String? wholeNumberError(String? value, {int min = 0}) {
  final number = int.tryParse(value?.trim() ?? '');
  if (number == null || number < min) {
    return min == 0 ? 'Enter 0 or more' : 'Enter $min or more';
  }
  return null;
}
