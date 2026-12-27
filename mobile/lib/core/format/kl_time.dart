/// Pickup and expiry times are shown in Asia/Kuala_Lumpur, which is UTC+8 all
/// year (no daylight saving).
const klOffset = Duration(hours: 8);

const _days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const _months = [
  'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', //
  'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
];

String _two(int n) => n.toString().padLeft(2, '0');

/// `2030-01-20 17:00`
String klDateTime(DateTime instant) {
  final kl = instant.toUtc().add(klOffset);
  return '${kl.year}-${_two(kl.month)}-${_two(kl.day)} '
      '${_two(kl.hour)}:${_two(kl.minute)}';
}

/// `17:00`
String klTime(DateTime instant) => klDateTime(instant).substring(11);

/// `Sun 20 Jan 2030`
String klDay(DateTime instant) {
  final kl = instant.toUtc().add(klOffset);
  return '${_days[kl.weekday - 1]} ${kl.day} ${_months[kl.month - 1]} ${kl.year}';
}

/// `Sun 20 Jan 2030, 17:00`
String klDayTime(DateTime instant) => '${klDay(instant)}, ${klTime(instant)}';

/// `Sun 20 Jan 2030, 17:00 – 18:00`
String klRange(DateTime start, DateTime end) =>
    '${klDay(start)}, ${klTime(start)} – '
    '${klDay(start) == klDay(end) ? '' : '${klDay(end)}, '}${klTime(end)}';
