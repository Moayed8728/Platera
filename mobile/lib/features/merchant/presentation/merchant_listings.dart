import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../data/merchant_api.dart';
import 'merchant_fields.dart';
import 'merchant_format.dart';

/// Every listing of the store, including inactive, hidden and expired ones,
/// with real stock figures. New listings start off sale.
class MerchantListingsTab extends ConsumerStatefulWidget {
  const MerchantListingsTab({required this.storeId, super.key});
  final String storeId;

  @override
  ConsumerState<MerchantListingsTab> createState() =>
      _MerchantListingsTabState();
}

class _MerchantListingsTabState extends ConsumerState<MerchantListingsTab> {
  late Future<MerchantPage<MerchantListing>> _listings = _load();

  Future<MerchantPage<MerchantListing>> _load() => allPages(
    (page) =>
        ref.read(merchantApiProvider).listings(widget.storeId, page: page),
  );

  void _reload() => setState(() {
    _listings = _load();
  });

  Future<void> _create() async {
    final api = ref.read(merchantApiProvider);
    final List<MerchantProduct> products;
    try {
      products = (await allPages((page) => api.products(page: page))).items
          .where((product) => product.active)
          .toList();
    } on Object catch (error) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(merchantMessage(error))));
      return;
    }
    if (!mounted) return;
    if (products.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Add an active product first, in the Products tab.'),
        ),
      );
      return;
    }
    final saved = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) =>
          NewListingForm(storeId: widget.storeId, products: products),
    );
    if (saved == true) _reload();
  }

  Future<void> _edit(MerchantListing listing) async {
    final saved = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => EditListingSheet(listing: listing),
    );
    if (saved == true) _reload();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _create,
        icon: const Icon(Icons.add),
        label: const Text('New listing'),
      ),
      body: FutureBuilder<MerchantPage<MerchantListing>>(
        future: _listings,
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
          final listings = snapshot.requireData.items;
          if (listings.isEmpty) {
            return const EmptyState(
              icon: Icons.inventory_2_outlined,
              title: 'No listings yet',
              message: 'Create a listing to offer surplus food at a discount.',
            );
          }
          return RefreshIndicator(
            onRefresh: () async {
              _reload();
              await _listings.then<void>((_) {}, onError: (_) {});
            },
            child: ListView.separated(
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.fromLTRB(
                AppSpacing.medium,
                AppSpacing.medium,
                AppSpacing.medium,
                96,
              ),
              itemCount: listings.length,
              separatorBuilder: (_, _) =>
                  const SizedBox(height: AppSpacing.small),
              itemBuilder: (_, index) => _ListingCard(
                listing: listings[index],
                onTap: () => _edit(listings[index]),
              ),
            ),
          );
        },
      ),
    );
  }
}

class _ListingCard extends StatelessWidget {
  const _ListingCard({required this.listing, required this.onTap});
  final MerchantListing listing;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final onSale = listing.eligibility == Eligibility.available;
    return Card(
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(AppRadius.card),
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.medium),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              TitleAndStatus(
                title: listing.name,
                status: Chip(
                  label: Text(listing.eligibility.label),
                  avatar: Icon(
                    onSale ? Icons.check_circle : Icons.pause_circle_outline,
                    size: 18,
                  ),
                ),
              ),
              DiscountPrice(
                currentPrice: listing.discountedPrice,
                originalPrice: listing.originalPrice,
              ),
              const SizedBox(height: AppSpacing.extraSmall),
              Text(
                '${listing.packageQuantity} ${listing.packageUnit.apiValue} per package · '
                '${listing.discountPercentage}% off',
              ),
              Text(
                'Stock ${listing.onHand} · reserved ${listing.reserved} · '
                'customers can buy ${listing.availablePackages}',
              ),
              Text('Expires ${klDateTime(listing.expiresAt)}'),
              Text(
                listing.storageUntil == null
                    ? 'No label date, so not used in meal plans'
                    : 'Keeps until ${klDateTime(listing.storageUntil!)}',
              ),
              if (listing.hidden)
                Text(
                  'Hidden by PLATERA moderation',
                  style: TextStyle(color: theme.colorScheme.error),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

class NewListingForm extends ConsumerStatefulWidget {
  const NewListingForm({
    required this.storeId,
    required this.products,
    super.key,
  });

  final String storeId;
  final List<MerchantProduct> products;

  @override
  ConsumerState<NewListingForm> createState() => _NewListingFormState();
}

class _NewListingFormState extends ConsumerState<NewListingForm> {
  final _form = GlobalKey<FormState>();
  final _original = TextEditingController();
  final _discounted = TextEditingController();
  final _stock = TextEditingController(text: '1');
  late String _productId = widget.products.first.id;
  DateTime? _expiresAt;
  String? _expiryError;
  bool _saving = false;

  @override
  void dispose() {
    _original.dispose();
    _discounted.dispose();
    _stock.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final expiry = _expiresAt;
    setState(
      () => _expiryError = expiry == null
          ? 'Choose an expiry'
          : (expiry.isAfter(DateTime.now()) ? null : 'Must be in the future'),
    );
    if (!_form.currentState!.validate() || _expiryError != null) return;
    setState(() => _saving = true);
    final ok = await runMerchantAction(
      context,
      () => ref.read(merchantApiProvider).createListing(widget.storeId, (
        productId: _productId,
        originalPrice: normalizeMoney(_original.text)!,
        discountedPrice: normalizeMoney(_discounted.text)!,
        expiresAt: expiry!,
        onHand: int.parse(_stock.text.trim()),
      )),
      success: 'Listing created. Turn it on to start selling.',
    );
    if (!mounted) return;
    setState(() => _saving = false);
    if (ok) Navigator.of(context).pop(true);
  }

  @override
  Widget build(BuildContext context) {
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
            Text('New listing', style: Theme.of(context).textTheme.titleLarge),
            const SizedBox(height: AppSpacing.medium),
            DropdownButtonFormField<String>(
              initialValue: _productId,
              isExpanded: true,
              decoration: const InputDecoration(labelText: 'Product'),
              items: [
                for (final product in widget.products)
                  DropdownMenuItem(
                    value: product.id,
                    child: Text(
                      '${product.name} (${product.packageQuantity} '
                      '${product.packageUnit.apiValue})',
                      overflow: TextOverflow.ellipsis,
                    ),
                  ),
              ],
              onChanged: (value) => setState(() => _productId = value!),
            ),
            const SizedBox(height: AppSpacing.regular),
            TextFormField(
              controller: _original,
              decoration: const InputDecoration(
                labelText: 'Original price (RM)',
              ),
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
              ),
              validator: moneyError,
            ),
            const SizedBox(height: AppSpacing.regular),
            TextFormField(
              controller: _discounted,
              decoration: const InputDecoration(labelText: 'Sale price (RM)'),
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
              ),
              validator: (value) => discountedError(value, _original.text),
            ),
            const SizedBox(height: AppSpacing.regular),
            TextFormField(
              controller: _stock,
              decoration: const InputDecoration(labelText: 'Packages in stock'),
              keyboardType: TextInputType.number,
              validator: wholeNumberError,
            ),
            const SizedBox(height: AppSpacing.regular),
            KlDateTimeField(
              label: 'Sell until',
              value: _expiresAt,
              errorText: _expiryError,
              onChanged: (value) => setState(() {
                _expiresAt = value;
                _expiryError = null;
              }),
            ),
            const SizedBox(height: AppSpacing.medium),
            PrimaryActionButton(
              label: 'Create listing',
              busy: _saving,
              onPressed: _save,
            ),
          ],
        ),
      ),
    );
  }
}

/// Prices, expiry, stock count and sale status of one listing, plus its
/// stock history. Only changed values are sent.
class EditListingSheet extends ConsumerStatefulWidget {
  const EditListingSheet({required this.listing, super.key});
  final MerchantListing listing;

  @override
  ConsumerState<EditListingSheet> createState() => _EditListingSheetState();
}

class _EditListingSheetState extends ConsumerState<EditListingSheet> {
  final _form = GlobalKey<FormState>();
  late final _original = TextEditingController(
    text: widget.listing.originalPrice,
  );
  late final _discounted = TextEditingController(
    text: widget.listing.discountedPrice,
  );
  late final _stock = TextEditingController(text: '${widget.listing.onHand}');
  late DateTime _expiresAt = widget.listing.expiresAt;
  late bool _active = widget.listing.active;
  String? _expiryError;
  bool _saving = false;
  late final Future<MerchantPage<InventoryEntry>> _history = ref
      .read(merchantApiProvider)
      .inventoryHistory(widget.listing.storeId, widget.listing.id);

  @override
  void dispose() {
    _original.dispose();
    _discounted.dispose();
    _stock.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final listing = widget.listing;
    final expiryChanged = _expiresAt != listing.expiresAt;
    setState(
      () => _expiryError = expiryChanged && !_expiresAt.isAfter(DateTime.now())
          ? 'Must be in the future'
          : null,
    );
    if (!_form.currentState!.validate() || _expiryError != null) return;
    final original = normalizeMoney(_original.text)!;
    final discounted = normalizeMoney(_discounted.text)!;
    final stock = int.parse(_stock.text.trim());
    setState(() => _saving = true);
    final ok = await runMerchantAction(
      context,
      () => ref
          .read(merchantApiProvider)
          .updateListing(
            listing.storeId,
            listing.id,
            originalPrice: original == listing.originalPrice ? null : original,
            discountedPrice: discounted == listing.discountedPrice
                ? null
                : discounted,
            expiresAt: expiryChanged ? _expiresAt : null,
            onHand: stock == listing.onHand ? null : stock,
            active: _active == listing.active ? null : _active,
          ),
      success: 'Listing saved',
    );
    if (!mounted) return;
    setState(() => _saving = false);
    if (ok) Navigator.of(context).pop(true);
  }

  @override
  Widget build(BuildContext context) {
    final listing = widget.listing;
    final theme = Theme.of(context);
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
            Text(listing.name, style: theme.textTheme.titleLarge),
            Text(
              '${listing.reserved} packages reserved by customers',
              style: theme.textTheme.bodySmall,
            ),
            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text('On sale'),
              subtitle: listing.hidden
                  ? const Text('Hidden by PLATERA moderation')
                  : null,
              value: _active,
              onChanged: (value) => setState(() => _active = value),
            ),
            TextFormField(
              controller: _original,
              decoration: const InputDecoration(
                labelText: 'Original price (RM)',
              ),
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
              ),
              validator: moneyError,
            ),
            const SizedBox(height: AppSpacing.regular),
            TextFormField(
              controller: _discounted,
              decoration: const InputDecoration(labelText: 'Sale price (RM)'),
              keyboardType: const TextInputType.numberWithOptions(
                decimal: true,
              ),
              validator: (value) => discountedError(value, _original.text),
            ),
            const SizedBox(height: AppSpacing.regular),
            TextFormField(
              controller: _stock,
              decoration: InputDecoration(
                labelText: 'Packages in stock',
                helperText: 'Physical count, at least ${listing.reserved}',
              ),
              keyboardType: TextInputType.number,
              validator: (value) =>
                  wholeNumberError(value, min: listing.reserved),
            ),
            const SizedBox(height: AppSpacing.regular),
            KlDateTimeField(
              label: 'Sell until',
              value: _expiresAt,
              errorText: _expiryError,
              onChanged: (value) => setState(() => _expiresAt = value),
            ),
            const SizedBox(height: AppSpacing.medium),
            PrimaryActionButton(
              label: 'Save listing',
              busy: _saving,
              onPressed: _save,
            ),
            const SizedBox(height: AppSpacing.large),
            _LabelDate(listing: listing),
            const SizedBox(height: AppSpacing.large),
            Text('Stock history', style: theme.textTheme.titleMedium),
            FutureBuilder<MerchantPage<InventoryEntry>>(
              future: _history,
              builder: (context, snapshot) {
                if (snapshot.connectionState != ConnectionState.done) {
                  return const LinearProgressIndicator();
                }
                if (snapshot.hasError) {
                  return Text(merchantMessage(snapshot.error));
                }
                final entries = snapshot.requireData.items;
                if (entries.isEmpty) return const Text('No stock changes yet');
                return Column(
                  children: [
                    for (final entry in entries)
                      ListTile(
                        dense: true,
                        contentPadding: EdgeInsets.zero,
                        leading: Icon(
                          entry.kind == 'INITIAL'
                              ? Icons.add_box_outlined
                              : Icons.edit_note,
                        ),
                        title: Text(
                          entry.previousOnHand == null
                              ? 'Started with ${entry.onHand}'
                              : 'Counted ${entry.previousOnHand} → ${entry.onHand}',
                        ),
                        subtitle: Text(
                          '${klDateTime(entry.occurredAt)} · '
                          '${entry.reserved} reserved',
                        ),
                      ),
                  ],
                );
              },
            ),
          ],
        ),
      ),
    );
  }
}

/// The date on the package label, which lets customers plan meals with this
/// listing. It is saved apart from the listing and never filled in from the
/// sale deadline.
class _LabelDate extends ConsumerStatefulWidget {
  const _LabelDate({required this.listing});
  final MerchantListing listing;

  @override
  ConsumerState<_LabelDate> createState() => _LabelDateState();
}

class _LabelDateState extends ConsumerState<_LabelDate> {
  late DateTime? _until = widget.listing.storageUntil;
  bool _checked = false;
  bool _busy = false;
  String? _error;

  Future<void> _run(Future<void> Function() action, String success) async {
    setState(() => _busy = true);
    final ok = await runMerchantAction(context, action, success: success);
    if (!mounted) return;
    setState(() => _busy = false);
    if (ok) Navigator.of(context).pop(true);
  }

  Future<void> _save() async {
    final until = _until;
    setState(
      () => _error = until == null
          ? 'Choose the date on the label'
          : (until.isAfter(DateTime.now()) ? null : 'Must be in the future'),
    );
    if (_error != null) return;
    await _run(
      () => ref
          .read(merchantApiProvider)
          .recordStorageDate(widget.listing.storeId, widget.listing.id, until!),
      'Label date saved',
    );
  }

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      Text('Label date', style: Theme.of(context).textTheme.titleMedium),
      const Text(
        'Customers can plan meals for the next days only with food whose '
        'label you checked. Adding packages or changing "Sell until" removes '
        'the date, so check the label again.',
      ),
      const SizedBox(height: AppSpacing.regular),
      KlDateTimeField(
        label: 'Keeps until, from the label',
        value: _until,
        errorText: _error,
        // A new date needs a new check.
        onChanged: (value) => setState(() {
          _until = value;
          _checked = false;
          _error = null;
        }),
      ),
      CheckboxListTile(
        contentPadding: EdgeInsets.zero,
        controlAffinity: ListTileControlAffinity.leading,
        title: const Text(
          'I read this date on the packages, and they were stored as the '
          'label says',
        ),
        value: _checked,
        onChanged: _busy ? null : (value) => setState(() => _checked = value!),
      ),
      OutlinedButton(
        onPressed: _checked && !_busy ? _save : null,
        child: const Text('Save label date'),
      ),
      if (widget.listing.storageUntil != null)
        TextButton(
          onPressed: _busy
              ? null
              : () => _run(
                  () => ref
                      .read(merchantApiProvider)
                      .withdrawStorageDate(
                        widget.listing.storeId,
                        widget.listing.id,
                      ),
                  'Label date removed',
                ),
          child: const Text('Remove label date'),
        ),
    ],
  );
}
