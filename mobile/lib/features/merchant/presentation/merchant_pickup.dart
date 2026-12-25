import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/merchant_api.dart';
import 'merchant_fields.dart';
import 'merchant_format.dart';

/// Pickup windows with real bookings. Capacity can't drop below bookings, and
/// booked or started windows keep their times (Java enforces both).
class MerchantPickupTab extends ConsumerStatefulWidget {
  const MerchantPickupTab({required this.storeId, super.key});
  final String storeId;

  @override
  ConsumerState<MerchantPickupTab> createState() => _MerchantPickupTabState();
}

class _MerchantPickupTabState extends ConsumerState<MerchantPickupTab> {
  late Future<MerchantPage<PickupWindow>> _windows = _load();

  Future<MerchantPage<PickupWindow>> _load() => allPages(
    (page) =>
        ref.read(merchantApiProvider).pickupWindows(widget.storeId, page: page),
  );

  void _reload() => setState(() {
    _windows = _load();
  });

  Future<void> _open({PickupWindow? window}) async {
    final saved = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => PickupWindowForm(storeId: widget.storeId, window: window),
    );
    if (saved == true) _reload();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _open,
        icon: const Icon(Icons.add),
        label: const Text('New window'),
      ),
      body: FutureBuilder<MerchantPage<PickupWindow>>(
        future: _windows,
        builder: (context, snapshot) {
          if (snapshot.connectionState != ConnectionState.done) {
            return const LoadingState();
          }
          if (snapshot.hasError) {
            return ErrorState(
              message: merchantMessage(snapshot.error),
              retry: _reload,
            );
          }
          final windows = snapshot.requireData.items;
          if (windows.isEmpty) {
            return const EmptyState(
              icon: Icons.schedule_outlined,
              title: 'No pickup windows',
              message: 'Customers choose a pickup window when they order.',
            );
          }
          final now = DateTime.now().toUtc();
          return RefreshIndicator(
            onRefresh: () async {
              _reload();
              await _windows.then<void>((_) {}, onError: (_) {});
            },
            child: ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.fromLTRB(
                AppSpacing.medium,
                AppSpacing.medium,
                AppSpacing.medium,
                96,
              ),
              children: [
                for (final window in windows)
                  Card(
                    child: ListTile(
                      leading: Icon(
                        window.startsAt.isAfter(now)
                            ? Icons.schedule
                            : Icons.history,
                      ),
                      title: Text(
                        '${klDateTime(window.startsAt)} – '
                        '${klTime(window.endsAt)}',
                      ),
                      subtitle: Text(
                        '${window.reserved} of ${window.capacity} booked · '
                        '${window.remaining} left',
                      ),
                      trailing: window.startsAt.isAfter(now)
                          ? const Icon(Icons.edit_outlined)
                          : null,
                      onTap: window.startsAt.isAfter(now)
                          ? () => _open(window: window)
                          : null,
                    ),
                  ),
              ],
            ),
          );
        },
      ),
    );
  }
}

class PickupWindowForm extends ConsumerStatefulWidget {
  const PickupWindowForm({required this.storeId, this.window, super.key});
  final String storeId;
  final PickupWindow? window;

  @override
  ConsumerState<PickupWindowForm> createState() => _PickupWindowFormState();
}

class _PickupWindowFormState extends ConsumerState<PickupWindowForm> {
  final _form = GlobalKey<FormState>();
  late final _capacity = TextEditingController(
    text: '${widget.window?.capacity ?? 5}',
  );
  late DateTime? _startsAt = widget.window?.startsAt;
  late DateTime? _endsAt = widget.window?.endsAt;
  String? _timeError;
  bool _saving = false;

  bool get _booked => (widget.window?.reserved ?? 0) > 0;

  @override
  void dispose() {
    _capacity.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final starts = _startsAt;
    final ends = _endsAt;
    setState(
      () => _timeError = switch ((starts, ends)) {
        (null, _) || (_, null) => 'Choose the start and end',
        (final s?, final e?) when !e.isAfter(s) =>
          'The end must be after the start',
        (final s?, _) when !s.isAfter(DateTime.now()) => 'Start in the future',
        _ => null,
      },
    );
    if (!_form.currentState!.validate() || _timeError != null) return;
    final capacity = int.parse(_capacity.text.trim());
    final window = widget.window;
    setState(() => _saving = true);
    final api = ref.read(merchantApiProvider);
    final ok = await runMerchantAction(
      context,
      () => window == null
          ? api.createPickupWindow(
              widget.storeId,
              startsAt: starts!,
              endsAt: ends!,
              capacity: capacity,
            )
          : api.updatePickupWindow(
              widget.storeId,
              window.id,
              startsAt: starts == window.startsAt ? null : starts,
              endsAt: ends == window.endsAt ? null : ends,
              capacity: capacity == window.capacity ? null : capacity,
            ),
      success: 'Pickup window saved',
    );
    if (!mounted) return;
    setState(() => _saving = false);
    if (ok) Navigator.of(context).pop(true);
  }

  @override
  Widget build(BuildContext context) {
    final window = widget.window;
    return Padding(
      padding: EdgeInsets.only(
        left: AppSpacing.medium,
        right: AppSpacing.medium,
        bottom: MediaQuery.viewInsetsOf(context).bottom + AppSpacing.medium,
      ),
      child: Form(
        key: _form,
        child: ListView(
          shrinkWrap: true,
          children: [
            Text(
              window == null ? 'New pickup window' : 'Edit pickup window',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            if (_booked)
              Text(
                '${window!.reserved} customers booked this window, so its '
                'times are fixed.',
              ),
            const SizedBox(height: AppSpacing.medium),
            IgnorePointer(
              ignoring: _booked,
              child: Column(
                children: [
                  KlDateTimeField(
                    label: 'Starts',
                    value: _startsAt,
                    onChanged: (value) => setState(() {
                      _startsAt = value;
                      final end = _endsAt;
                      if (end == null || !end.isAfter(value)) {
                        _endsAt = value.add(const Duration(hours: 1));
                      }
                    }),
                  ),
                  const SizedBox(height: AppSpacing.regular),
                  KlDateTimeField(
                    label: 'Ends',
                    value: _endsAt,
                    errorText: _timeError,
                    onChanged: (value) => setState(() => _endsAt = value),
                  ),
                ],
              ),
            ),
            const SizedBox(height: AppSpacing.regular),
            TextFormField(
              controller: _capacity,
              decoration: InputDecoration(
                labelText: 'Customers per window',
                helperText: window == null
                    ? null
                    : 'At least ${window.reserved} (already booked)',
              ),
              keyboardType: TextInputType.number,
              validator: (value) => wholeNumberError(
                value,
                min: window == null || window.reserved == 0
                    ? 1
                    : window.reserved,
              ),
            ),
            const SizedBox(height: AppSpacing.medium),
            PrimaryActionButton(
              label: 'Save window',
              busy: _saving,
              onPressed: _save,
            ),
          ],
        ),
      ),
    );
  }
}
