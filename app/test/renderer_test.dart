import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:sketch2app/render/sketch_widgets.dart';
import 'package:sketch2app/render/spec_renderer.dart';
import 'package:sketch2app/spec/spec.dart';

AppSpec _example(String stem) => parseSpecString(
  File('../spec/examples/$stem.json').readAsStringSync(),
).spec!;

List<String> _exampleStems() =>
    (Directory('../spec/examples')
            .listSync()
            .whereType<File>()
            .map((f) => f.uri.pathSegments.last)
            .toList()
          ..sort())
        .map((n) => n.replaceAll('.json', ''))
        .toList();

/// Phone-sized surface so overflow bugs show up as test failures.
Future<void> _pumpPreview(WidgetTester tester, AppSpec spec) async {
  tester.view.physicalSize = const Size(400, 800);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);
  await tester.pumpWidget(MaterialApp(home: SpecPreview(spec: spec)));
  await tester.pumpAndSettle();
}

void main() {
  group('every screen of every example renders without exceptions', () {
    for (final stem in _exampleStems()) {
      testWidgets(stem, (tester) async {
        final spec = _example(stem);
        tester.view.physicalSize = const Size(400, 800);
        tester.view.devicePixelRatio = 1;
        addTearDown(tester.view.reset);
        for (final screen in spec.screens) {
          await tester.pumpWidget(
            MaterialApp(
              theme: sketchTheme(),
              home: SpecScreenView(spec: spec, screen: screen),
            ),
          );
          await tester.pumpAndSettle();
          expect(tester.takeException(), isNull, reason: '${screen.id} threw');
        }
      });
    }
  });

  testWidgets('login -> list: Sign in navigates to the list screen', (
    tester,
  ) async {
    await _pumpPreview(tester, _example('10_login_list_nav'));
    expect(find.text('Forgot password?'), findsOneWidget);
    await tester.enterText(find.widgetWithText(TextField, 'Email'), 'a@b.com');
    expect(find.text('a@b.com'), findsOneWidget);
    await tester.tap(find.text('Sign in'));
    await tester.pumpAndSettle();
    expect(find.text('Home'), findsOneWidget);
    expect(find.text('Item'), findsNWidgets(5));
    // The appbar back button returns to the login screen.
    await tester.tap(find.byType(BackButton));
    await tester.pumpAndSettle();
    expect(find.text('Sign in'), findsOneWidget);
  });

  testWidgets('cards, bottom nav and FAB navigate', (tester) async {
    await _pumpPreview(tester, _example('11_shop_3screen'));
    await tester.tap(find.byType(Card).first);
    await tester.pumpAndSettle();
    expect(find.text('Detail'), findsOneWidget);
    await tester.tap(find.text('Add to cart'));
    await tester.pumpAndSettle();
    expect(find.text('Checkout'), findsOneWidget);
    await tester.tap(find.byType(FloatingActionButton));
    await tester.pumpAndSettle();
    expect(find.text('Shop'), findsWidgets);
    await tester.tap(find.widgetWithText(NavigationDestination, 'Cart'));
    await tester.pumpAndSettle();
    expect(find.text('Checkout'), findsOneWidget);
  });

  testWidgets('checkbox, switch and radio keep their state', (tester) async {
    await _pumpPreview(tester, _example('06_settings'));
    await tester.tap(find.text('Share usage data'));
    await tester.tap(find.text('Dark mode'));
    await tester.tap(find.text('Friends'));
    await tester.pump();
    expect(
      tester.widget<CheckboxListTile>(find.byType(CheckboxListTile)).value,
      isTrue,
    );
    expect(
      tester
          .widget<SwitchListTile>(
            find.widgetWithText(SwitchListTile, 'Dark mode'),
          )
          .value,
      isTrue,
    );
    final group = tester.widget<RadioGroup<int>>(find.byType(RadioGroup<int>));
    expect(group.groupValue, 1);
  });

  testWidgets(
    'an icon + avatar row inside a narrow card wraps instead of overflowing',
    (tester) async {
      // Found end to end on a synthetic photo: four cards side by side leave each inner row ~54 px, less
      // than an icon button (48) + avatar (40) + gap.
      const spec =
          r'{"v":1,"screens":[{"id":"cards","title":"Cards","body":{"t":"col","c":[{"t":"row","c":[{"t":"card","c":[{"t":"text","v":"Title","s":"h2"},{"t":"row","c":[{"t":"icon","name":"circle"},{"t":"avatar"}]}]},{"t":"card","c":[{"t":"text","v":"Title","s":"h2"},{"t":"row","c":[{"t":"icon","name":"circle"},{"t":"avatar"}]}]},{"t":"card","c":[{"t":"text","v":"Title","s":"h2"},{"t":"row","c":[{"t":"icon","name":"circle"},{"t":"avatar"}]}]},{"t":"text","v":"More"}]}]}}]}';
      await _pumpPreview(tester, parseSpecString(spec).spec!);
      expect(tester.takeException(), isNull);
      expect(find.byType(Wrap), findsNWidgets(3));
    },
  );

  group('goldens (first screen, 400x800)', () {
    for (final stem in _exampleStems()) {
      testWidgets(stem, (tester) async {
        await _pumpPreview(tester, _example(stem));
        await expectLater(
          find.byType(SpecPreview),
          matchesGoldenFile('goldens/$stem.png'),
        );
      });
    }
  });

  testWidgets('a back or menu icon listed first leads the app bar', (
    tester,
  ) async {
    await _pumpPreview(tester, parseSpecString(appBarIconsSpec).spec!);
    final home = tester.widget<AppBar>(find.byType(AppBar));
    expect(home.leading, isA<IconButton>());
    expect(home.actions, hasLength(1)); // search
    await tester.tap(find.text('Open'));
    await tester.pumpAndSettle();
    expect(find.text('Items'), findsOneWidget);
    expect(find.byIcon(Icons.more_vert), findsOneWidget);
    // The drawn back arrow (no link) goes back.
    await tester.tap(find.byType(BackButton));
    await tester.pumpAndSettle();
    expect(find.text('Open'), findsOneWidget);
  });

  testWidgets(
    'secure multiline input and a 15-item row render without errors',
    (tester) async {
      await _pumpPreview(tester, parseSpecString(edgeCaseSpec).spec!);
      expect(tester.takeException(), isNull);
      expect(tester.widget<TextField>(find.byType(TextField)).maxLines, 1);
      expect(find.text('Item 7'), findsOneWidget);
    },
  );
}

/// App bars whose first icon is navigation: menu (linked) on the home screen, an unlinked back arrow
/// on the list screen (implied from corner marks in a photographed sketch, 2026-10-12).
const appBarIconsSpec =
    r'{"v":1,"screens":[{"id":"home","title":"Home","appbar":{"t":"appbar","title":"Home","icons":[{"t":"icon","name":"menu","go":"list"},{"t":"icon","name":"search"}]},"body":{"t":"col","c":[{"t":"btn","label":"Open","go":"list"}]}},{"id":"list","title":"List","appbar":{"t":"appbar","title":"List","icons":[{"t":"icon","name":"back"},{"t":"icon","name":"more"}]},"body":{"t":"col","c":[{"t":"text","v":"Items"}]}}]}';

/// Regression spec from the end-to-end run: a secure field also marked multiline (Flutter asserts on
/// obscured multi-line text) and a 15-item row (fixed-width icons alone overflow a phone).
const edgeCaseSpec =
    r'{"v":1,"screens":[{"id":"login","title":"Login","body":{"t":"col","c":[{"t":"input","label":"Password","secure":true,"multiline":true},{"t":"row","c":[{"t":"icon","name":"circle"},{"t":"icon","name":"circle"},{"t":"icon","name":"circle"},{"t":"icon","name":"circle"},{"t":"avatar"},{"t":"avatar"},{"t":"avatar"},{"t":"text","v":"Item 0"},{"t":"text","v":"Item 1"},{"t":"text","v":"Item 2"},{"t":"text","v":"Item 3"},{"t":"text","v":"Item 4"},{"t":"text","v":"Item 5"},{"t":"text","v":"Item 6"},{"t":"text","v":"Item 7"}]}]}}]}';
