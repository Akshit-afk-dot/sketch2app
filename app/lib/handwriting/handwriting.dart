/// Handwriting reading for element labels via ML Kit Digital Ink Recognition (on-device).
///
/// Why ML Kit instead of our own model: reading arbitrary English handwriting needs far more real data
/// than a 4-week project can collect; ML Kit runs offline once its ~20 MB `en-US` pack is downloaded.
/// Our own models handle what ML Kit cannot: which strokes are text and which element they label.
library;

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
  for (final e in list.elements) {
    if (e.type.hasText && (e.textStrokes.isNotEmpty || reader.readsImage)) {
      final text = await reader.read([
        for (final id in e.textStrokes) ?strokes[id],
      ], e.box);
      e.text = text == null ? null : tidyLabel(text);
    }
  }
}

/// Hand-lettered labels made into UI text. Sketches are often lettered in capitals, which recognizers
/// misread in a few typical ways (photo test, 2026-10-12: "EMA|L", "SIGN (N"). Inside a word with
/// capitals and no lower-case letters, `|`, `l`, an interior `!` and an unpaired bracket are an I. A label
/// in capitals of 4+ letters then becomes sentence case ("SIGN IN" -> "Sign in"), as real UI text is;
/// shorter ones (OK, PIN, OTP, list marks like X5) are kept as written.
String tidyLabel(String text) {
  final fixed = text.split(' ').map(_fixCapitalWord).join(' ');
  final letters = fixed.replaceAll(RegExp('[^A-Za-z]'), '');
  if (letters.length < 4 || letters != letters.toUpperCase()) return fixed;
  final lower = fixed.toLowerCase();
  final first = lower.indexOf(RegExp('[a-z]'));
  return lower.substring(0, first) +
      lower[first].toUpperCase() +
      lower.substring(first + 1);
}

String _fixCapitalWord(String w) {
  final letters = w.replaceAll(RegExp('[^A-Za-z]'), '');
  if (!letters.contains(RegExp('[A-Z]')) ||
      letters.contains(RegExp('[a-km-z]'))) {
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
