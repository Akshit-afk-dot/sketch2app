/// Built-in sample sketches, drawn programmatically per the legend. They let the demo run even if
/// nobody draws, and give device tests a reproducible input.
library;

import 'ink_model.dart';
import 'sketch_builder.dart';

class SampleSketch {
  const SampleSketch(this.name, this._make);
  final String name;
  final SketchBuilder Function() _make;

  InkDocument build() => _make().doc;

  /// The sample with what its placeholder words say: they are squiggles, not letters, so no
  /// handwriting reader can read them (the app reads these instead; see KnownLabelsReader).
  (InkDocument, Map<int, String>) buildWithLabels() {
    final b = _make();
    return (b.doc, b.labels);
  }
}

const sampleSketches = [
  SampleSketch('Login -> list (2 screens)', _loginList),
  SampleSketch('Settings', _settings),
  SampleSketch('Shop (grid + bottom nav + FAB)', _shop),
  SampleSketch('Profile', _profile),
];

SketchBuilder _loginList() {
  final b = SketchBuilder()
    ..frame(0, 0, 360, 760)
    ..frame(480, 0, 360, 760);
  b.imageBox(30, 50, 300, 150);
  b.input(30, 270, 300, 44, 5, text: 'Email');
  b.input(30, 360, 300, 44, 8, text: 'Password');
  b.button(30, 440, 300, 50, 7, text: 'Sign in');
  b.word(100, 520, 9, text: 'Forgot password?');
  b.arrow(330, 465, 540, 300);
  b.word(600, 22, 5, text: 'Items');
  b.line(480, 64, 840, 64);
  b.rect(500, 100, 250, 120);
  b.imageBox(515, 112, 90, 90);
  b.word(620, 150, 4, text: 'Item');
  b.word(775, 150, 2, size: 14, text: 'x5');
  return b;
}

SketchBuilder _settings() {
  final b = SketchBuilder()..frame(0, 0, 360, 760);
  b.word(110, 22, 8, text: 'Settings');
  b.line(0, 64, 360, 64);
  for (var k = 0; k < 2; k++) {
    final y = 110 + k * 60.0;
    b.word(30, y, 7, text: const ['Wi-Fi', 'Dark mode'][k]);
    b.rect(260, y, 60, 26);
    b.ellipse(275, y + 13, 9, 9);
  }
  b.line(20, 240, 340, 241);
  for (var k = 0; k < 3; k++) {
    b.ellipse(40, 290 + k * 40.0, 10, 10);
    b.word(60, 282 + k * 40.0, 5, text: const ['Small', 'Medium', 'Large'][k]);
  }
  b.button(30, 450, 300, 50, 6, text: 'Save');
  return b;
}

SketchBuilder _shop() {
  final b = SketchBuilder()..frame(0, 0, 360, 760);
  b.word(120, 22, 4, text: 'Shop');
  b.line(0, 64, 360, 64);
  for (var c = 0; c < 2; c++) {
    final x = 20 + c * 170.0;
    b.rect(x, 90, 150, 170);
    b.imageBox(x + 10, 100, 130, 100);
    b.word(x + 10, 215, 5, text: 'Sneakers');
  }
  b.word(330, 170, 2, size: 14, text: 'x6');
  b.ellipse(305, 600, 24, 24);
  b.line(293, 600, 317, 600);
  b.line(305, 588, 305, 612);
  b.rect(0, 680, 360, 80);
  for (final x in [60.0, 180.0, 300.0]) {
    b.ellipse(x, 705, 11, 11);
  }
  return b;
}

SketchBuilder _profile() {
  final b = SketchBuilder()..frame(0, 0, 360, 760);
  b.ellipse(180, 110, 50, 50);
  b.ellipse(180, 98, 17, 17);
  b.word(130, 175, 6, text: 'Ada Lovelace');
  b.line(130, 200, 236, 200);
  b.wavy(40, 240, 280);
  b.wavy(40, 262, 250);
  b.button(30, 300, 140, 48, 6, text: 'Follow');
  b.button(190, 300, 140, 48, 7, text: 'Message');
  b.line(20, 380, 340, 381);
  for (var k = 0; k < 2; k++) {
    final y = 410 + k * 60.0;
    b.word(30, y, 8, text: const ['Public profile', 'Notifications'][k]);
    b.rect(260, y, 60, 26);
    b.ellipse(275, y + 13, 9, 9);
  }
  return b;
}
