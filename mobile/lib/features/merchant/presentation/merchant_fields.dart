import 'package:flutter/material.dart';

import 'merchant_format.dart';

/// Date and time chosen as Kuala Lumpur wall-clock time; [value] is an instant.
class KlDateTimeField extends StatelessWidget {
  const KlDateTimeField({
    required this.label,
    required this.value,
    required this.onChanged,
    this.errorText,
    super.key,
  });

  final String label;
  final DateTime? value;
  final ValueChanged<DateTime> onChanged;
  final String? errorText;

  Future<void> _pick(BuildContext context) async {
    final now = DateTime.now().toUtc();
    final (initialDate, initialTime) = toKl(
      value ?? now.add(const Duration(hours: 2)),
    );
    final (today, _) = toKl(now);
    final date = await showDatePicker(
      context: context,
      initialDate: initialDate.isBefore(today) ? today : initialDate,
      firstDate: today,
      lastDate: today.add(const Duration(days: 365)),
    );
    if (date == null || !context.mounted) return;
    final time = await showTimePicker(
      context: context,
      initialTime: initialTime,
    );
    if (time == null) return;
    onChanged(fromKl(date, time));
  }

  @override
  Widget build(BuildContext context) {
    final current = value;
    return InkWell(
      onTap: () => _pick(context),
      borderRadius: BorderRadius.circular(12),
      child: InputDecorator(
        decoration: InputDecoration(
          labelText: label,
          helperText: 'Kuala Lumpur time',
          errorText: errorText,
          suffixIcon: const Icon(Icons.event),
        ),
        child: Text(current == null ? 'Choose' : klDateTime(current)),
      ),
    );
  }
}
