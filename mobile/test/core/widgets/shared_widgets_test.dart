import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:platera/core/theme/app_theme.dart';
import 'package:platera/core/widgets/component_gallery.dart';
import 'package:platera/core/widgets/customer_navigation.dart';
import 'package:platera/core/widgets/shared_widgets.dart';

Widget _app(Widget child, {double textScale = 1}) => MaterialApp(
  theme: appTheme(),
  builder: (context, child) => MediaQuery(
    data: MediaQuery.of(context)
        .copyWith(textScaler: TextScaler.linear(textScale)),
    child: child!,
  ),
  home: Scaffold(body: child),
);

void _noop() {}

void main() {
  testWidgets('legacy product card call sites stay compatible', (tester) async {
    await tester.pumpWidget(
      _app(
        ProductCard(
          name: 'Synthetic lentils',
          packageLabel: '500 g package',
          priceLabel: 'RM 4.50',
          onTap: () {},
        ),
      ),
    );

    expect(find.text('Synthetic lentils'), findsOneWidget);
    expect(find.text('500 g package'), findsOneWidget);
    expect(find.text('RM 4.50'), findsOneWidget);
  });

  testWidgets('product card keeps its price visible beside an add action', (
    tester,
  ) async {
    await tester.pumpWidget(
      _app(
        ProductCard(
          name: 'Synthetic chickpeas',
          packageLabel: '400 g package',
          priceLabel: 'RM 3.20',
          onTap: () {},
          onAdd: () {},
        ),
      ),
    );

    expect(find.text('RM 3.20'), findsOneWidget);
    expect(find.byTooltip('Add Synthetic chickpeas to cart'), findsOneWidget);
  });

  testWidgets('search field clears text and reports active filters', (
    tester,
  ) async {
    final controller = TextEditingController(text: 'rice');
    addTearDown(controller.dispose);
    String? changed;
    await tester.pumpWidget(
      _app(
        SearchFilterField(
          controller: controller,
          filterCount: 2,
          onChanged: (value) => changed = value,
          onFilterPressed: () {},
        ),
      ),
    );

    expect(find.byTooltip('Filters, 2 active'), findsOneWidget);
    await tester.tap(find.byTooltip('Clear search'));
    await tester.pump();
    expect(controller.text, isEmpty);
    expect(changed, isEmpty);
    expect(find.byTooltip('Clear search'), findsNothing);
  });

  testWidgets('busy primary action blocks repeat presses accessibly', (
    tester,
  ) async {
    var pressed = false;
    await tester.pumpWidget(
      _app(
        PrimaryActionButton(
          label: 'Continue',
          busy: true,
          onPressed: () => pressed = true,
        ),
      ),
    );

    expect(find.bySemanticsLabel('Continue in progress'), findsOneWidget);
    await tester.tap(find.byType(FilledButton));
    expect(pressed, isFalse);
  });

  testWidgets('discount badge and original price require a valid reduction', (
    tester,
  ) async {
    await tester.pumpWidget(
      _app(
        const Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            DiscountBadge(currentPrice: '5.00', originalPrice: '10.00'),
            DiscountPrice(currentPrice: '5.00', originalPrice: '10.00'),
          ],
        ),
      ),
    );

    expect(find.text('50% off'), findsOneWidget);
    expect(find.text('RM 5.00'), findsOneWidget);
    expect(find.text('Was RM 10.00'), findsOneWidget);

    await tester.pumpWidget(
      _app(const DiscountPrice(currentPrice: '10.00', originalPrice: '5.00')),
    );
    expect(find.text('Was RM 5.00'), findsNothing);
    expect(find.text('RM 10.00'), findsOneWidget);

    await tester.pumpWidget(
      _app(const DiscountPrice(currentPrice: '9.99', originalPrice: '10.00')),
    );
    expect(find.text('Was RM 10.00'), findsOneWidget);
  });

  testWidgets('offer card exposes package and availability as text', (
    tester,
  ) async {
    await tester.pumpWidget(
      _app(
        ListView(
          children: [
            OfferCard(
              name: 'Synthetic apples',
              packageLabel: '3 pieces',
              currentPrice: '2.50',
              originalPrice: '4.00',
              availabilityLabel: '4 packages available',
              onTap: () {},
            ),
          ],
        ),
      ),
    );

    expect(find.text('Synthetic apples'), findsOneWidget);
    expect(find.text('3 pieces'), findsOneWidget);
    expect(find.text('4 packages available'), findsOneWidget);
    expect(find.text('RM 2.50'), findsOneWidget);
    expect(find.text('Was RM 4.00'), findsOneWidget);
  });

  testWidgets('offer skeleton announces loading without claiming stock', (
    tester,
  ) async {
    await tester.pumpWidget(
      _app(ListView(children: const [OfferCardSkeleton()])),
    );

    expect(find.bySemanticsLabel('Loading offer'), findsOneWidget);
    expect(find.textContaining('available'), findsNothing);
  });

  testWidgets('offer skeleton fits a compact screen with large text', (
    tester,
  ) async {
    tester.view.devicePixelRatio = 1;
    tester.view.physicalSize = const Size(320, 700);
    await tester.pumpWidget(
      _app(ListView(children: const [OfferCardSkeleton()]), textScale: 2),
    );
    expect(tester.takeException(), isNull);
    tester.view.resetPhysicalSize();
    tester.view.resetDevicePixelRatio();
  });

  testWidgets('image placeholder has a readable semantic label', (
    tester,
  ) async {
    await tester.pumpWidget(
      _app(const AppImage(semanticLabel: 'Synthetic rice photo')),
    );

    expect(find.bySemanticsLabel('Synthetic rice photo'), findsOneWidget);
    expect(find.byIcon(Icons.image_not_supported_outlined), findsOneWidget);
  });

  testWidgets('customer navigation keeps destinations and cart labelled', (
    tester,
  ) async {
    var selected = -1;
    await tester.pumpWidget(
      _app(
        CustomerNavigationShell(
          title: 'Customer home',
          selectedIndex: 0,
          cartItemCount: 3,
          onCartPressed: () {},
          onDestinationSelected: (index) => selected = index,
          child: const Text('Customer content'),
        ),
      ),
    );

    expect(find.byTooltip('Shopping cart, 3 items'), findsOneWidget);
    expect(find.text('Customer home'), findsOneWidget);
    expect(find.text('Meals'), findsOneWidget);
    expect(find.text('Orders'), findsOneWidget);
    expect(find.text('Profile'), findsOneWidget);
    await tester.tap(find.text('Meals'));
    expect(selected, 1);
  });

  testWidgets('one cart item is read out in the singular', (tester) async {
    await tester.pumpWidget(
      _app(
        CustomerNavigationShell(
          title: 'Customer home',
          selectedIndex: 0,
          cartItemCount: 1,
          onCartPressed: () {},
          onDestinationSelected: (_) {},
          child: const SizedBox(),
        ),
      ),
    );
    expect(find.byTooltip('Shopping cart, 1 item'), findsOneWidget);
  });

  testWidgets('navigation shell fits a compact screen with large text', (
    tester,
  ) async {
    tester.view.devicePixelRatio = 1;
    tester.view.physicalSize = const Size(320, 700);
    await tester.pumpWidget(
      _app(
        CustomerNavigationShell(
          title: 'Customer home',
          selectedIndex: 0,
          cartItemCount: 0,
          onCartPressed: () {},
          onDestinationSelected: (_) {},
          child: const Text('Customer content'),
        ),
        textScale: 2,
      ),
    );
    expect(tester.takeException(), isNull);
    tester.view.resetPhysicalSize();
    tester.view.resetDevicePixelRatio();
  });

  testWidgets('individual shared states fit compact large text', (
    tester,
  ) async {
    tester.view.devicePixelRatio = 1;
    tester.view.physicalSize = const Size(320, 700);
    final states = <Widget>[
      const LoadingState(label: 'Loading preview results'),
      const OfferCardSkeleton(),
      const EmptyState(
        title: 'No saved items',
        message: 'Your saved offers will appear here.',
      ),
      ErrorState(
        title: 'Preview error state',
        message: 'The sample request could not be completed.',
        retry: _noop,
      ),
      const PrimaryActionButton(
        label: 'Search offers',
        icon: Icons.search,
        onPressed: _noop,
      ),
    ];
    for (final state in states) {
      await tester.pumpWidget(_app(state, textScale: 2));
      expect(
        tester.takeException(),
        isNull,
        reason: state.runtimeType.toString(),
      );
    }
    tester.view.resetPhysicalSize();
    tester.view.resetDevicePixelRatio();
  });

  testWidgets('gallery lays out on compact and wide screens with large text', (
    tester,
  ) async {
    for (final size in [const Size(320, 700), const Size(900, 900)]) {
      tester.view.devicePixelRatio = 1;
      tester.view.physicalSize = size;
      await tester.pumpWidget(
        _app(SharedComponentGallery(key: ValueKey(size)), textScale: 2),
      );
      await tester.pump();
      expect(tester.takeException(), isNull);
      expect(
        find.text('Preview only · synthetic store and product details'),
        findsOneWidget,
      );
      await tester.scrollUntilVisible(
        find.text('Jasmine rice'),
        240,
        scrollable: find.byType(Scrollable).first,
      );
      expect(tester.takeException(), isNull);
      expect(find.text('Jasmine rice'), findsOneWidget);
      await tester.scrollUntilVisible(
        find.text('States and actions'),
        120,
        scrollable: find.byType(Scrollable).first,
      );
      expect(tester.takeException(), isNull);
      await tester.scrollUntilVisible(
        find.bySemanticsLabel('Loading offer'),
        120,
        scrollable: find.byType(Scrollable).first,
      );
      expect(tester.takeException(), isNull);
    }
    tester.view.resetPhysicalSize();
    tester.view.resetDevicePixelRatio();
  });

  testWidgets('error state retries from an accessible action', (tester) async {
    var retried = false;
    await tester.pumpWidget(
      _app(
        ErrorState(
          message: 'Offers could not be loaded.',
          retry: () => retried = true,
        ),
      ),
    );
    await tester.tap(find.text('Try again'));
    expect(retried, isTrue);
  });

  testWidgets('confirmation dialog returns the customer decision', (
    tester,
  ) async {
    bool? result;
    await tester.pumpWidget(
      _app(
        Builder(
          builder: (context) => FilledButton(
            onPressed: () async {
              result = await showConfirmationDialog(
                context,
                title: 'Remove item?',
                message: 'This only changes the draft basket.',
                confirmLabel: 'Remove',
                destructive: true,
              );
            },
            child: const Text('Open confirmation'),
          ),
        ),
      ),
    );
    await tester.tap(find.text('Open confirmation'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cancel'));
    await tester.pumpAndSettle();
    expect(result, isFalse);
  });
}
