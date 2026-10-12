/// Handwriting reading for element labels via ML Kit Digital Ink Recognition (on-device).
///
/// Why ML Kit instead of our own model: reading arbitrary English handwriting needs far more real data
/// than a 4-week project can collect; ML Kit runs offline once its ~20 MB `en-US` pack is downloaded.
/// Our own models handle what ML Kit cannot: which strokes are text and which element they label.
library;

import 'dart:math' as math;

import 'package:google_mlkit_digital_ink_recognition/google_mlkit_digital_ink_recognition.dart'
    as mlkit;

import '../ink/ink_model.dart';
import '../recognize/elements.dart';

abstract interface class HandwritingReader {
  /// True when reading works offline right now (model pack present).
  Future<bool> isReady();

  /// One-time setup; may need network. Returns whether the reader is ready afterwards.
  Future<bool> prepare({bool wifiOnly = false});

  /// Best reading of [strokes], or null when nothing legible.
  Future<String?> read(List<InkStroke> strokes, Box area);

  /// True when the reader sees the image, not just strokes (OCR on a photo): it can then read an element
  /// whose handwriting was not separated into text strokes (e.g. a label fused into its button outline).
  bool get readsImage => false;
}

/// Fills `text` of every element that carries handwriting. One element at a time: the ML Kit recognizer
/// is a single native instance, and firing dozens of reads at it at once gains little and is a crash risk.
Future<void> readElementTexts(
  HandwritingReader reader,
  ElementList list,
  Map<int, InkStroke> strokes,
) async {
  final unread = <SketchElement>[];
  var anyRead = false;
  for (final e in list.elements) {
    if (e.type.hasText && (e.textStrokes.isNotEmpty || reader.readsImage)) {
      final text = await reader.read([
        for (final id in e.textStrokes) ?strokes[id],
      ], e.box);
      e.text = text == null ? null : tidyLabel(text);
      if (text != null) anyRead = true;
      if (text == null && e.type == ElementType.text) unread.add(e);
    }
  }
  // OCR reads every word in a photo, so a small "text" mark it found no word in is a symbol (an arrow, a
  // dot), not writing: an icon. Only when OCR read something, so a failed OCR changes nothing; Digital Ink
  // reads strokes one element at a time and gets no such hint. Small: under 12% of the screen's width
  // (a back arrow in the photo test was 7%; one written word is wider).
  if (!reader.readsImage || !anyRead) return;
  final widths = {for (final f in list.frames) f.id: f.box.w};
  for (final e in unread) {
    final u = widths[e.frame];
    if (u != null && math.max(e.box.w, e.box.h) < 0.12 * u) {
      e
        ..type = ElementType.icon
        ..symbol = true;
    }
  }
}

/// Hand-lettered labels made into UI text. Sketches are often lettered in capitals, which recognizers
/// misread in a few typical ways (photo tests, 2026-10-12: "EMA|L", "SIGN (N", "SALE!|", "BUy"). A bar or
/// bracket at either end of the label is the side of the box it is written in, and is dropped. Inside a
/// word with capitals and no lower-case letters, `|`, `l`, an interior `!` and an unpaired bracket are an
/// I. A label in capitals of 4+ letters (at least two written as capitals; see [_lowerOnlyShape]) then
/// becomes sentence case ("SIGN IN" -> "Sign in"), as real UI text is; shorter ones (OK, PIN, OTP, list
/// marks like X5) are kept as written.
String tidyLabel(String text) {
  final inner = _trimBoxSides(text);
  if (inner.isEmpty) return text.trim();
  final fixed = inner.split(' ').map(_fixCapitalWord).join(' ');
  final letters = fixed.replaceAll(RegExp('[^A-Za-z]'), '');
  final capitals = letters.replaceAll(RegExp('[^A-Z]'), '').length;
  if (letters.length < 4 || capitals < 2 || letters.contains(_lowerOnlyShape)) {
    return fixed;
  }
  final lower = fixed.toLowerCase();
  final first = lower.indexOf(RegExp('[a-z]'));
  return lower.substring(0, first) +
      lower[first].toUpperCase() +
      lower.substring(first + 1);
}

/// Drops `|`, `[`, `]` and unpaired round brackets (with spaces) from both ends of [text].
String _trimBoxSides(String text) {
  var t = text.trim();
  while (t.isNotEmpty) {
    final first = t[0];
    final last = t[t.length - 1];
    final opens = '('.allMatches(t).length;
    final closes = ')'.allMatches(t).length;
    if ('|[]'.contains(first) || (first == '(' && opens > closes)) {
      t = t.substring(1).trimLeft();
    } else if ('|[]'.contains(last) || (last == ')' && closes > opens)) {
      t = t.substring(0, t.length - 1).trimRight();
    } else {
      break;
    }
  }
  return t;
}

/// Lower-case letters whose handwritten shape differs from the capital. The others (c o s u v w x y z,
/// and l, read for I) are written alike in both cases, so OCR picks either for capitals: "BUy" for BUY.
final _lowerOnlyShape = RegExp('[abd-kmnp-rt]');

String _fixCapitalWord(String w) {
  final letters = w.replaceAll(RegExp('[^A-Za-z]'), '');
  if (!letters.contains(RegExp('[A-Z]')) || letters.contains(_lowerOnlyShape)) {
    return w;
  }
  bool isLetter(int i) =>
      i >= 0 && i < w.length && RegExp('[A-Za-z|]').hasMatch(w[i]);
  final paired =
      '('.allMatches(w).length == ')'.allMatches(w).length &&
      '['.allMatches(w).length == ']'.allMatches(w).length;
  final out = StringBuffer();
  for (var i = 0; i < w.length; i++) {
    final c = w[i];
    final misread =
        c == 'l' ||
        c == '|' ||
        (c == '!' && isLetter(i - 1) && isLetter(i + 1)) ||
        ('()[]'.contains(c) && !paired);
    out.write(misread ? 'I' : c);
  }
  return out.toString();
}

/// Labels known in advance for particular strokes (the bundled samples: their words are squiggles, not
/// letters). Keyed by stroke object, not id: a stroke drawn later can reuse an erased stroke's id. Any
/// other handwriting goes to [fallback].
class KnownLabelsReader implements HandwritingReader {
  KnownLabelsReader(this.labels, this.fallback);

  final Map<InkStroke, String> labels;
  final HandwritingReader fallback;

  @override
  Future<bool> isReady() async => true;

  @override
  Future<bool> prepare({bool wifiOnly = false}) =>
      fallback.prepare(wifiOnly: wifiOnly);

  @override
  bool get readsImage => false;

  @override
  Future<String?> read(List<InkStroke> strokes, Box area) async {
    final known = [for (final s in strokes) ?labels[s]];
    return known.isNotEmpty ? known.join(' ') : fallback.read(strokes, area);
  }
}

final _listMark = RegExp(r'^\s*[xX×*]\s*\d{1,2}\s*$');

class MlKitHandwritingReader implements HandwritingReader {
  MlKitHandwritingReader({this.languageCode = 'en-US'})
    : _recognizer = mlkit.DigitalInkRecognizer(languageCode: languageCode);

  final String languageCode;
  final mlkit.DigitalInkRecognizer _recognizer;
  final _models = mlkit.DigitalInkRecognizerModelManager();

  @override
  Future<bool> isReady() => _models.isModelDownloaded(languageCode);

  @override
  Future<bool> prepare({bool wifiOnly = false}) async {
    if (await isReady()) return true;
    return _models.downloadModel(languageCode, isWifiRequired: wifiOnly);
  }

  @override
  Future<String?> read(List<InkStroke> strokes, Box area) async {
    if (strokes.isEmpty) return null;
    final ink = mlkit.Ink()
      ..strokes = [
        for (final s in strokes)
          mlkit.Stroke()
            ..points = [
              for (final p in s.points)
                mlkit.StrokePoint(x: p.x - area.x, y: p.y - area.y, t: p.t),
            ],
      ];
    final candidates = await _recognizer.recognize(
      ink,
      context: mlkit.DigitalInkRecognitionContext(
        writingArea: mlkit.WritingArea(width: area.w, height: area.h),
      ),
    );
    if (candidates.isEmpty) return null;
    // "x5" is easily read as "xs" or "x 5"; if any top candidate is a list mark, the writer meant one.
    final mark = candidates
        .take(3)
        .where((c) => _listMark.hasMatch(c.text))
        .firstOrNull;
    final text = (mark ?? candidates.first).text.trim();
    return text.isEmpty ? null : text;
  }

  Future<void> close() => _recognizer.close();

  @override
  bool get readsImage => false;
}

/// Used where ML Kit does not exist (tests, desktop builds) or before the language pack is downloaded:
/// the pipeline still runs and the layout falls back to generic labels.
class NoHandwritingReader implements HandwritingReader {
  const NoHandwritingReader();
  @override
  Future<bool> isReady() async => false;
  @override
  Future<bool> prepare({bool wifiOnly = false}) async => false;
  @override
  Future<String?> read(List<InkStroke> strokes, Box area) async => null;
  @override
  bool get readsImage => false;
}
