import 'package:flutter/material.dart';

import '../../marketplace/presentation/marketplace_imagery.dart';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/network/api_client.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../catalog_listing.dart';
import '../data/merchant_api.dart';
import 'merchant_format.dart';

/// The merchant's own products. Dietary and allergen facts are not collected:
/// PLATERA has no verified evidence for them yet, so they stay unknown.
class MerchantProductsTab extends ConsumerStatefulWidget {
  const MerchantProductsTab({super.key});

  @override
  ConsumerState<MerchantProductsTab> createState() =>
      _MerchantProductsTabState();
}

class _MerchantProductsTabState extends ConsumerState<MerchantProductsTab> {
  late Future<MerchantPage<MerchantProduct>> _products = _load();
  String _search = '';
  String? _category;

  Future<MerchantPage<MerchantProduct>> _load() =>
      allPages((page) => ref.read(merchantApiProvider).products(page: page));

  void _reload() => setState(() {
    _products = _load();
  });

  Future<void> _open({MerchantProduct? product}) async {
    final saved = await showModalBottomSheet<bool>(
      context: context,
      isScrollControlled: true,
      showDragHandle: true,
      builder: (_) => ProductForm(product: product),
    );
    if (saved == true) _reload();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _open,
        icon: const Icon(Icons.add),
        label: const Text('New product'),
      ),
      body: FutureBuilder<MerchantPage<MerchantProduct>>(
        future: _products,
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
          final products = snapshot.requireData.items;
          if (products.isEmpty) {
            return const EmptyState(
              icon: Icons.category_outlined,
              title: 'No products yet',
              message:
                  'Describe a product once, then list it as often as '
                  'you have surplus.',
            );
          }
          final categories = products
              .map((product) => product.category)
              .whereType<String>()
              .toSet();
          final results = products.where(
            (product) =>
                product.name.toLowerCase().contains(_search) &&
                (_category == null || product.category == _category),
          );
          return ListView(
            padding: const EdgeInsets.fromLTRB(
              AppSpacing.medium,
              AppSpacing.medium,
              AppSpacing.medium,
              96,
            ),
            children: [
              TextField(
                decoration: const InputDecoration(
                  prefixIcon: Icon(Icons.search),
                  hintText: 'Find a product',
                ),
                onChanged: (value) =>
                    setState(() => _search = value.trim().toLowerCase()),
              ),
              if (categories.length > 1)
                Wrap(
                  spacing: 6,
                  children: [
                    for (final category in categories)
                      FilterChip(
                        label: Text(category),
                        selected: _category == category,
                        onSelected: (selected) => setState(
                          () => _category = selected ? category : null,
                        ),
                      ),
                  ],
                ),
              if (results.isEmpty)
                const ListTile(title: Text('No matching products')),
              for (final product in results)
                ListTile(
                  dense: true,
                  contentPadding: EdgeInsets.zero,
                  leading: ClipRRect(
                    borderRadius: BorderRadius.circular(8),
                    child: SizedBox.square(
                      dimension: 42,
                      child: AppImage(
                        image: marketplacePhoto(product.category),
                        aspectRatio: 1,
                        semanticLabel: 'Category illustration',
                      ),
                    ),
                  ),
                  title: Text(product.name),
                  subtitle: Text(
                    [
                      '${product.packageQuantity} ${product.packageUnit.apiValue}',
                      ?product.category,
                      if (product.ingredientId == null) 'ingredient unknown',
                      if (!product.active) 'turned off',
                      if (product.listed) 'listed',
                    ].join(' · '),
                  ),
                  trailing: const Icon(Icons.edit_outlined),
                  onTap: () => _open(product: product),
                ),
            ],
          );
        },
      ),
    );
  }
}

class ProductForm extends ConsumerStatefulWidget {
  const ProductForm({this.product, super.key});
  final MerchantProduct? product;

  @override
  ConsumerState<ProductForm> createState() => _ProductFormState();
}

class _ProductFormState extends ConsumerState<ProductForm> {
  final _form = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.product?.name);
  late final _description = TextEditingController(
    text: widget.product?.description,
  );
  late final _category = TextEditingController(text: widget.product?.category);
  late final _quantity = TextEditingController(
    text: widget.product?.packageQuantity,
  );
  late PackageUnit _unit = widget.product?.packageUnit ?? PackageUnit.grams;
  late bool _active = widget.product?.active ?? true;
  bool _saving = false;
  bool _loadingIngredients = false;
  late String? _ingredientId = widget.product?.ingredientId;
  String? _ingredientName;

  Future<void> _chooseIngredient() async {
    setState(() => _loadingIngredients = true);
    final items = <Map<String, dynamic>>[];
    try {
      final api = ref.read(apiClientProvider);
      for (var page = 0; ; page++) {
        final response = await api.get<Map<String, dynamic>>(
          '/api/v1/merchant/ingredients',
          queryParameters: {'page': page, 'size': 100},
        );
        final body = response.data!;
        items.addAll((body['items'] as List).cast<Map<String, dynamic>>());
        if (items.length >= (body['total'] as int) ||
            (body['items'] as List).isEmpty) {
          break;
        }
      }
      if (!mounted) return;
      final selection = await showModalBottomSheet<Map<String, dynamic>>(
        context: context,
        showDragHandle: true,
        builder: (context) => SafeArea(
          child: ListView(
            children: [
              ListTile(
                title: const Text('No match'),
                onTap: () => Navigator.pop(context, <String, dynamic>{}),
              ),
              for (final item in items)
                ListTile(
                  title: Text(item['name'] as String),
                  onTap: () => Navigator.pop(context, item),
                ),
            ],
          ),
        ),
      );
      if (mounted && selection != null) {
        setState(() {
          _ingredientId = selection['id'] as String?;
          _ingredientName = selection['name'] as String?;
        });
      }
    } catch (_) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
            content: Text('Ingredients could not be loaded. Please retry.'),
          ),
        );
      }
    } finally {
      if (mounted) setState(() => _loadingIngredients = false);
    }
  }

  /// Listed products keep name, package and ingredient (Java returns 409).
  bool get _identityLocked => widget.product?.listed ?? false;

  @override
  void dispose() {
    for (final controller in [_name, _description, _category, _quantity]) {
      controller.dispose();
    }
    super.dispose();
  }

  String? _quantityError(String? value) {
    final text = value?.trim() ?? '';
    if (!quantityPattern.hasMatch(text) || double.parse(text) <= 0) {
      return 'Enter a positive amount with up to 3 decimals';
    }
    if (_unit == PackageUnit.each &&
        text.contains('.') &&
        double.parse(text) != double.parse(text).truncateToDouble()) {
      return 'Items must be a whole number';
    }
    return null;
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    setState(() => _saving = true);
    final fields = (
      name: _name.text.trim(),
      description: emptyToNull(_description.text),
      category: emptyToNull(_category.text),
      // Ingredient mapping is reviewed with the Cognitive module; it is kept
      // as stored and never guessed from the product name.
      ingredientId: _ingredientId,
      packageQuantity: _quantity.text.trim(),
      packageUnit: _unit,
    );
    final api = ref.read(merchantApiProvider);
    final product = widget.product;
    final ok = await runMerchantAction(
      context,
      () => product == null
          ? api.createProduct(fields)
          : api.updateProduct(product.id, fields, active: _active),
      success: 'Product saved',
    );
    if (!mounted) return;
    setState(() => _saving = false);
    if (ok) Navigator.of(context).pop(true);
  }

  @override
  Widget build(BuildContext context) {
    final editing = widget.product != null;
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
              editing ? 'Edit product' : 'New product',
              style: Theme.of(context).textTheme.titleLarge,
            ),
            if (_identityLocked)
              const Text(
                'This product is listed, so its name and package are fixed.',
              ),
            const SizedBox(height: AppSpacing.medium),
            TextFormField(
              controller: _name,
              enabled: !_identityLocked,
              decoration: const InputDecoration(labelText: 'Product name'),
              validator: (value) => requiredText(value, max: 160),
            ),
            const SizedBox(height: AppSpacing.regular),
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: TextFormField(
                    controller: _quantity,
                    enabled: !_identityLocked,
                    decoration: const InputDecoration(
                      labelText: 'Package size',
                    ),
                    keyboardType: const TextInputType.numberWithOptions(
                      decimal: true,
                    ),
                    validator: _quantityError,
                  ),
                ),
                const SizedBox(width: AppSpacing.regular),
                Expanded(
                  child: DropdownButtonFormField<PackageUnit>(
                    isExpanded: true,
                    initialValue: _unit,
                    decoration: const InputDecoration(labelText: 'Unit'),
                    items: const [
                      DropdownMenuItem(
                        value: PackageUnit.grams,
                        child: Text('grams'),
                      ),
                      DropdownMenuItem(
                        value: PackageUnit.milliliters,
                        child: Text('millilitres'),
                      ),
                      DropdownMenuItem(
                        value: PackageUnit.each,
                        child: Text('items'),
                      ),
                    ],
                    onChanged: _identityLocked
                        ? null
                        : (value) => setState(() => _unit = value!),
                  ),
                ),
              ],
            ),
            const Text('Enter 1 kg as 1000 grams and 1 L as 1000 millilitres.'),
            const SizedBox(height: AppSpacing.regular),
            TextFormField(
              controller: _category,
              decoration: const InputDecoration(
                labelText: 'Category (optional)',
              ),
              validator: (value) => optionalText(value, max: 80),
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
            if (editing)
              SwitchListTile(
                contentPadding: EdgeInsets.zero,
                title: const Text('Product active'),
                subtitle: const Text(
                  'Turned-off products can\'t be sold or listed',
                ),
                value: _active,
                onChanged: (value) => setState(() => _active = value),
              ),
            const SizedBox(height: AppSpacing.small),
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text('Matched ingredient'),
              subtitle: Text(
                _ingredientName ??
                    (_ingredientId == null
                        ? 'Unknown. Meal suggestions cannot use this product yet.'
                        : 'Matched to a PLATERA ingredient'),
              ),
              trailing: _loadingIngredients
                  ? const CircularProgressIndicator()
                  : const Icon(Icons.chevron_right),
              onTap: _identityLocked || _saving || _loadingIngredients
                  ? null
                  : _chooseIngredient,
            ),
            const SizedBox(height: AppSpacing.small),
            Text(
              'Dietary and allergen information: unknown. PLATERA does not '
              'infer it from names.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: AppSpacing.medium),
            PrimaryActionButton(
              label: editing ? 'Save product' : 'Create product',
              busy: _saving,
              onPressed: _save,
            ),
          ],
        ),
      ),
    );
  }
}
