import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/format/kl_time.dart';
import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../../marketplace/data/checkout_repository.dart';
import '../data/cognitive_models.dart';
import '../data/cognitive_providers.dart';
import '../data/cognitive_repository.dart';
import 'cognitive_widgets.dart';
import 'result_screen.dart';

/// Positive amount with up to three decimals, whole for counted items.
bool validQuantity(String text, String unit) => RegExp(
  unit == 'EACH'
      ? r'^[1-9][0-9]{0,8}$'
      : r'^(?=[0-9.]*[1-9])(?:0|[1-9][0-9]{0,8})(?:\.[0-9]{1,3})?$',
).hasMatch(text);

/// The customer's own pantry. Java holds the only copy.
class PantryScreen extends ConsumerStatefulWidget {
  const PantryScreen({super.key});

  @override
  ConsumerState<PantryScreen> createState() => _PantryScreenState();
}

class _PantryScreenState extends ConsumerState<PantryScreen> {
  final _search = TextEditingController();

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  Future<void> _refresh() async {
    ref.invalidate(pantryProvider);
    await ref.read(pantryProvider.future).then<void>((_) {}, onError: (_) {});
  }

  @override
  Widget build(BuildContext context) {
    final pantry = ref.watch(pantryProvider);
    return CognitivePage(
      title: 'My pantry',
      onRefresh: _refresh,
      children: pantry.when(
        skipLoadingOnReload: true,
        loading: () => const [ResultSkeleton(label: 'Loading your pantry')],
        error: (error, _) => [
          CognitiveError(error: error, feature: 'Your pantry', retry: _refresh),
        ],
        data: _entries,
      ),
    );
  }

  List<Widget> _entries(List<PantryEntry> all) {
    final names = ref.watch(ingredientNamesProvider);
    final query = _search.text.trim().toLowerCase();
    final shown = [
      for (final entry in all)
        if (_name(names, entry).toLowerCase().contains(query)) entry,
    ];
    final now = DateTime.now();
    final soon = all
        .where(
          (entry) =>
              entry.expiresAt != null &&
              entry.expiresAt!.isAfter(now) &&
              entry.expiresAt!.difference(now).inDays < 3,
        )
        .length;
    final undated = all.where((entry) => entry.expiresAt == null).length;
    return [
      AccentPanel(
        icon: Icons.kitchen,
        title: all.length == 1
            ? '1 item at home'
            : '${all.length} items at home',
        subtitle: all.isEmpty
            ? 'Saved to your account, not this phone'
            : '$soon to use within 3 days · $undated with no date',
      ),
      const SizedBox(height: AppSpacing.regular),
      Wrap(
        spacing: AppSpacing.small,
        children: [
          FilledButton.icon(
            onPressed: () => editPantry(context),
            icon: const Icon(Icons.add),
            label: const Text('Add ingredient'),
          ),
          OutlinedButton.icon(
            onPressed: () => context.push('/customer/meals/camera'),
            icon: const Icon(Icons.center_focus_strong),
            label: const Text('Scan'),
          ),
        ],
      ),
      const SizedBox(height: AppSpacing.regular),
      if (all.isEmpty)
        const EmptyState(
          icon: Icons.kitchen_outlined,
          title: 'Nothing here yet',
          message: 'Add what you have so meal plans can use it first.',
        )
      else ...[
        SearchFilterField(
          controller: _search,
          hintText: 'Find in your pantry',
          onChanged: (_) => setState(() {}),
        ),
        const SizedBox(height: AppSpacing.small),
        if (shown.isEmpty) const Text('Nothing in your pantry matches.'),
        for (final entry in shown)
          _PantryCard(
            key: ValueKey(entry.id),
            entry: entry,
            name: _name(names, entry),
          ),
      ],
    ];
  }

  static String _name(Map<String, String> names, PantryEntry entry) =>
      titleCase(
        names[entry.ingredientId] ??
            'ingredient ${entry.ingredientId.substring(0, 8)}',
      );
}

class _PantryCard extends ConsumerStatefulWidget {
  const _PantryCard({required this.entry, required this.name, super.key});
  final PantryEntry entry;
  final String name;

  @override
  ConsumerState<_PantryCard> createState() => _PantryCardState();
}

class _PantryCardState extends ConsumerState<_PantryCard> {
  bool _busy = false;

  Future<void> _change(
    Future<void> Function(CognitiveRepository repository) action,
    String done,
  ) async {
    if (_busy) return;
    setState(() => _busy = true);
    final messenger = ScaffoldMessenger.of(context);
    String note;
    try {
      await action(ref.read(cognitiveRepositoryProvider));
      HapticFeedback.selectionClick();
      note = done;
    } on CognitiveFailure catch (failure) {
      note = cognitiveMessage(failure);
    }
    // Conflicts and lost answers also need the latest list from Java.
    if (mounted) {
      ref.invalidate(pantryProvider);
      setState(() => _busy = false);
    }
    messenger
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(content: Text(note)));
  }

  Future<void> _use() async {
    final quantity = await showDialog<String>(
      context: context,
      builder: (_) => _UseDialog(entry: widget.entry, name: widget.name),
    );
    if (quantity == null) return;
    final key = newCheckoutIdempotencyKey();
    await _change(
      (repository) => repository.consumePantry(widget.entry, quantity, key),
      '${amountText(quantity, widget.entry.unit)} of ${widget.name} used',
    );
  }

  Future<void> _remove() async {
    final sure = await showConfirmationDialog(
      context,
      title: 'Remove ${widget.name}?',
      message: 'This deletes the item from your pantry.',
      confirmLabel: 'Remove',
      destructive: true,
    );
    if (!sure) return;
    await _change(
      (repository) => repository.removePantry(widget.entry),
      '${widget.name} removed',
    );
  }

  @override
  Widget build(BuildContext context) {
    final entry = widget.entry;
    final theme = Theme.of(context);
    final expiry = entry.expiresAt;
    final past = expiry != null && !expiry.isAfter(DateTime.now());
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.regular),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(widget.name, style: theme.textTheme.titleMedium),
            Text(
              [
                amountText(entry.quantity, entry.unit),
                if (entry.fromCamera) 'confirmed from a photo',
              ].join(' · '),
            ),
            Row(
              children: [
                Icon(
                  past
                      ? Icons.warning_amber
                      : expiry == null
                      ? Icons.help_outline
                      : Icons.event,
                  size: 16,
                  color: past ? theme.colorScheme.error : null,
                ),
                const SizedBox(width: 4),
                Expanded(
                  child: Text(
                    expiry == null
                        ? 'No date. Check it before you use it.'
                        : past
                        ? 'Past the date you entered, ${klDay(expiry)}'
                        : 'Use by ${klDay(expiry)}',
                  ),
                ),
              ],
            ),
            Wrap(
              children: [
                TextButton(
                  onPressed: _busy ? null : _use,
                  child: Text(
                    'I used some',
                    semanticsLabel: 'Use ${widget.name}',
                  ),
                ),
                TextButton(
                  onPressed: _busy
                      ? null
                      : () => editPantry(context, entry: entry),
                  child: Text('Edit', semanticsLabel: 'Edit ${widget.name}'),
                ),
                TextButton(
                  onPressed: _busy ? null : _remove,
                  child: Text(
                    'Remove',
                    semanticsLabel: 'Remove ${widget.name}',
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

/// Nothing is deducted for a recommendation or a purchase, only when the
/// customer says what they used.
class _UseDialog extends StatefulWidget {
  const _UseDialog({required this.entry, required this.name});
  final PantryEntry entry;
  final String name;

  @override
  State<_UseDialog> createState() => _UseDialogState();
}

class _UseDialogState extends State<_UseDialog> {
  final _quantity = TextEditingController();

  @override
  void dispose() {
    _quantity.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final text = _quantity.text.trim();
    final valid = validQuantity(text, widget.entry.unit);
    final tooMuch =
        valid && double.parse(text) > double.parse(widget.entry.quantity);
    return AlertDialog(
      title: Text('How much ${widget.name.toLowerCase()} did you use?'),
      content: TextField(
        controller: _quantity,
        autofocus: true,
        keyboardType: const TextInputType.numberWithOptions(decimal: true),
        onChanged: (_) => setState(() {}),
        decoration: InputDecoration(
          labelText: 'Amount in ${_unitName(widget.entry.unit)}',
          helperText:
              'You have ${amountText(widget.entry.quantity, widget.entry.unit)}',
          errorText: tooMuch
              ? 'That is more than you have'
              : text.isNotEmpty && !valid
              ? 'Enter a positive amount'
              : null,
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(context),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: valid && !tooMuch
              ? () => Navigator.pop(context, text)
              : null,
          child: const Text('Confirm used'),
        ),
      ],
    );
  }
}

String _unitName(String unit) => switch (unit) {
  'G' => 'grams',
  'ML' => 'millilitres',
  _ => 'pieces',
};

/// Opens the add or edit form. Returns true once Java has saved it.
Future<bool> editPantry(
  BuildContext context, {
  PantryEntry? entry,
  Recognition? recognition,
}) async =>
    await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      useSafeArea: true,
      showDragHandle: true,
      builder: (_) => PantryForm(entry: entry, recognition: recognition),
    ) ??
    false;

class PantryForm extends ConsumerStatefulWidget {
  const PantryForm({this.entry, this.recognition, super.key});
  final PantryEntry? entry;
  final Recognition? recognition;

  @override
  ConsumerState<PantryForm> createState() => _PantryFormState();
}

class _PantryFormState extends ConsumerState<PantryForm> {
  late String? _ingredientId =
      widget.entry?.ingredientId ?? widget.recognition?.ingredientId;
  late final _quantity = TextEditingController(
    text: widget.entry == null
        ? ''
        : amountText(widget.entry!.quantity, 'G').split(' ').first,
  );
  late String _unit = widget.entry?.unit ?? 'G';
  late DateTime? _expiry = widget.entry?.expiresAt;
  bool _busy = false;
  bool _photoConfirmed = false;
  String? _problem;

  /// One key per form: saving again after a lost answer can't add it twice.
  /// Editing any field makes it a new request with a new key.
  String _key = newCheckoutIdempotencyKey();

  void _edited(VoidCallback change) => setState(() {
    change();
    _key = newCheckoutIdempotencyKey();
    _photoConfirmed = false;
    _problem = null;
  });

  @override
  void dispose() {
    _quantity.dispose();
    super.dispose();
  }

  Future<void> _pickExpiry() async {
    final today = DateTime.now().toUtc().add(klOffset);
    final first = DateTime(today.year, today.month, today.day);
    final saved = _expiry?.toUtc().add(klOffset);
    final initial = saved == null
        ? first
        : DateTime(saved.year, saved.month, saved.day);
    final date = await showDatePicker(
      context: context,
      firstDate: initial.isBefore(first) ? initial : first,
      lastDate: DateTime(first.year + 5),
      initialDate: initial,
      helpText: 'Date on the package',
    );
    if (date == null) return;
    // The end of that day in Kuala Lumpur.
    _edited(
      () => _expiry = DateTime.utc(
        date.year,
        date.month,
        date.day,
        23,
        59,
        59,
      ).subtract(klOffset),
    );
  }

  Future<void> _save() async {
    if (_busy) return;
    final repository = ref.read(cognitiveRepositoryProvider);
    final entry = widget.entry;
    final input = PantryInput(
      ingredientId: _ingredientId!,
      quantity: _quantity.text.trim(),
      unit: _unit,
      expiresAt: _expiry,
      recognitionId: widget.recognition?.id,
    );
    setState(() {
      _busy = true;
      _problem = null;
    });
    try {
      if (entry != null) {
        await repository.correctPantry(entry, input);
      } else {
        if (widget.recognition case final recognition? when !_photoConfirmed) {
          await repository.confirmRecognition(recognition.id, input);
          _photoConfirmed = true;
        }
        await repository.addPantry(input, _key);
      }
      HapticFeedback.lightImpact();
      ref.invalidate(pantryProvider);
      if (mounted) Navigator.pop(context, true);
    } on CognitiveFailure catch (failure) {
      ref.invalidate(pantryProvider);
      if (mounted) {
        setState(
          () => _problem = failure.code == 'PANTRY_VERSION_CHANGED'
              ? 'This item was changed somewhere else, so nothing was saved. '
                    'Close this and open the latest version.'
              : cognitiveMessage(failure),
        );
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final names = ref.watch(ingredientNamesProvider);
    final quantity = _quantity.text.trim();
    final valid = validQuantity(quantity, _unit);
    final name = _ingredientId == null
        ? null
        : titleCase(names[_ingredientId] ?? 'Selected ingredient');
    return SingleChildScrollView(
      padding: EdgeInsets.fromLTRB(
        16,
        0,
        16,
        16 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            widget.entry == null ? 'Add to pantry' : 'Edit pantry item',
            style: Theme.of(context).textTheme.titleLarge,
          ),
          const SizedBox(height: AppSpacing.regular),
          Card(
            margin: EdgeInsets.zero,
            child: ListTile(
              leading: const Icon(Icons.eco_outlined),
              title: Text(name ?? 'Choose an ingredient'),
              trailing: const Icon(Icons.search),
              onTap: _busy
                  ? null
                  : () async {
                      final chosen = await pickIngredient(
                        context,
                        title: 'Choose an ingredient',
                      );
                      if (chosen != null) {
                        _edited(() => _ingredientId = chosen.id);
                      }
                    },
            ),
          ),
          const SizedBox(height: AppSpacing.regular),
          TextField(
            controller: _quantity,
            enabled: !_busy,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            onChanged: (_) => _edited(() {}),
            decoration: InputDecoration(
              labelText: 'Amount in ${_unitName(_unit)}',
              errorText: quantity.isEmpty || valid
                  ? null
                  : _unit == 'EACH'
                  ? 'Enter a whole number'
                  : 'Enter an amount like 250 or 0.5',
            ),
          ),
          const SizedBox(height: AppSpacing.small),
          SegmentedButton<String>(
            showSelectedIcon: false,
            segments: const [
              ButtonSegment(value: 'G', label: Text('g')),
              ButtonSegment(value: 'ML', label: Text('ml')),
              ButtonSegment(value: 'EACH', label: Text('pcs')),
            ],
            selected: {_unit},
            onSelectionChanged: _busy
                ? null
                : (value) => _edited(() => _unit = value.single),
          ),
          ListTile(
            contentPadding: EdgeInsets.zero,
            leading: const Icon(Icons.event),
            title: Text(
              _expiry == null ? 'No use-by date' : 'Use by ${klDay(_expiry!)}',
            ),
            subtitle: _expiry == null
                ? const Text('Optional. Unknown doesn\'t mean safe.')
                : null,
            onTap: _busy ? null : _pickExpiry,
            trailing: _expiry == null
                ? const Icon(Icons.chevron_right)
                : IconButton(
                    tooltip: 'Clear date',
                    onPressed: _busy
                        ? null
                        : () => _edited(() => _expiry = null),
                    icon: const Icon(Icons.clear),
                  ),
          ),
          if (_problem != null)
            Semantics(
              liveRegion: true,
              child: Text(
                _problem!,
                style: TextStyle(color: Theme.of(context).colorScheme.error),
              ),
            ),
          const SizedBox(height: AppSpacing.small),
          PrimaryActionButton(
            label: 'Confirm and save',
            busy: _busy,
            onPressed: _ingredientId != null && valid ? _save : null,
          ),
        ],
      ),
    );
  }
}
