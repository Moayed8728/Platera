import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/merchant_api.dart';
import 'merchant_format.dart';

/// Creates a store, or edits [store] when given. Returns the saved store.
Future<MerchantStore?> showStoreForm(
  BuildContext context, {
  MerchantStore? store,
}) => showModalBottomSheet<MerchantStore>(
  context: context,
  isScrollControlled: true,
  showDragHandle: true,
  builder: (_) => StoreForm(store: store),
);

class StoreForm extends ConsumerStatefulWidget {
  const StoreForm({this.store, super.key});
  final MerchantStore? store;

  @override
  ConsumerState<StoreForm> createState() => _StoreFormState();
}

class _StoreFormState extends ConsumerState<StoreForm> {
  final _form = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.store?.name);
  late final _city = TextEditingController(text: widget.store?.city);
  late final _description = TextEditingController(
    text: widget.store?.description,
  );
  late final _instructions = TextEditingController(
    text: widget.store?.pickupInstructions,
  );
  late bool _active = widget.store?.active ?? true;
  bool _saving = false;

  @override
  void dispose() {
    for (final controller in [_name, _city, _description, _instructions]) {
      controller.dispose();
    }
    super.dispose();
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    setState(() => _saving = true);
    final api = ref.read(merchantApiProvider);
    final fields = (
      name: _name.text.trim(),
      city: _city.text.trim(),
      description: emptyToNull(_description.text),
      pickupInstructions: emptyToNull(_instructions.text),
    );
    MerchantStore? saved;
    final ok = await runMerchantAction(context, () async {
      saved = widget.store == null
          ? await api.createStore(fields)
          : await api.updateStore(widget.store!.id, fields, active: _active);
    });
    if (!mounted) return;
    setState(() => _saving = false);
    if (ok) Navigator.of(context).pop(saved);
  }

  @override
  Widget build(BuildContext context) {
    final editing = widget.store != null;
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
              editing ? 'Edit store' : 'New store',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            const SizedBox(height: AppSpacing.medium),
            TextFormField(
              controller: _name,
              decoration: const InputDecoration(labelText: 'Store name'),
              validator: (value) => requiredText(value, max: 120),
            ),
            const SizedBox(height: AppSpacing.regular),
            TextFormField(
              controller: _city,
              decoration: const InputDecoration(labelText: 'City'),
              validator: (value) => requiredText(value, max: 100),
            ),
            const SizedBox(height: AppSpacing.regular),
            TextFormField(
              controller: _description,
              decoration: const InputDecoration(
                labelText: 'Description (optional)',
              ),
              maxLines: 2,
              validator: optionalText,
            ),
            const SizedBox(height: AppSpacing.regular),
            TextFormField(
              controller: _instructions,
              decoration: const InputDecoration(
                labelText: 'Pickup instructions (optional)',
              ),
              maxLines: 2,
              validator: optionalText,
            ),
            if (editing)
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Store open'),
                subtitle: const Text('Closed stores are hidden from customers'),
                value: _active,
                onChanged: (value) => setState(() => _active = value),
              ),
            const SizedBox(height: AppSpacing.medium),
            PrimaryActionButton(
              label: editing ? 'Save store' : 'Create store',
              busy: _saving,
              onPressed: _save,
            ),
          ],
        ),
      ),
    );
  }
}
