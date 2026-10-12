import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:sketch2app/handwriting/handwriting.dart';
import 'package:sketch2app/ink/ink_model.dart';
import 'package:sketch2app/recognize/onnx_recognizer.dart';
import 'package:sketch2app/ui/app_settings.dart';
import 'package:sketch2app/ui/settings_page.dart';

class _NoReader implements HandwritingReader {
  @override
  Future<bool> isReady() async => false;
  @override
  Future<bool> prepare({bool wifiOnly = false}) async => false;
  @override
  Future<String?> read(List<InkStroke> strokes, Box area) async => null;
  @override
  bool get readsImage => false;
}

void main() {
  testWidgets('layout section stays readable at phone width', (tester) async {
    // A 412 dp wide phone: the layout selector used to squeeze its title into a one-letter column.
    tester.view.physicalSize = const Size(412 * 3, 915 * 3);
    tester.view.devicePixelRatio = 3;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      MaterialApp(
        home: SettingsPage(
          settings: AppSettings.memory(),
          handwriting: _NoReader(),
          recognizer: OnnxStrokeRecognizer(),
        ),
      ),
    );
    await tester.pump();
    await tester.scrollUntilVisible(find.text('On-device'), 200);
    expect(tester.getSize(find.text('Layout engine')).width, greaterThan(40));
    expect(
      tester.getSize(find.byType(SegmentedButton<String>)).width,
      greaterThan(300),
    );
    expect(tester.takeException(), isNull);
  });
}
