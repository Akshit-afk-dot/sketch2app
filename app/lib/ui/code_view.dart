/// Read-only Dart code view with lightweight syntax highlighting.
///
/// A ~60-line regex tokenizer instead of a package: `flutter_highlight` is unmaintained (last release
/// 2021, pre-Dart-3), and generated code only needs keywords, strings, comments, numbers and types.
library;

import 'package:flutter/material.dart';

final _token = RegExp(
  r'(?<comment>//[^\n]*)'
  r"|(?<string>'(?:\\.|[^'\\])*')"
  r'|(?<number>\b\d+(?:\.\d+)?\b)'
  r'|(?<keyword>\b(?:import|class|extends|const|final|return|void|if|else|for|var|super|this|true|false|null|required|static|async|await|in)\b)'
  r'|(?<annotation>@\w+)'
  r'|(?<type>\b[A-Z]\w*\b)',
);

/// Splits [code] into styled spans. Pure function so it can be unit-tested. Colours suit the scheme's
/// brightness (the code panel is always dark; light schemes are for tests and other callers).
List<TextSpan> highlightDart(String code, ColorScheme scheme) {
  final dark = scheme.brightness == Brightness.dark;
  final styles = {
    'comment': TextStyle(color: scheme.outline, fontStyle: FontStyle.italic),
    'string': TextStyle(
      color: dark ? const Color(0xFFA6DA95) : const Color(0xFF2E7D32),
    ),
    'number': TextStyle(
      color: dark ? const Color(0xFFF5A97F) : const Color(0xFFAD1457),
    ),
    'keyword': TextStyle(color: scheme.primary, fontWeight: FontWeight.w600),
    'annotation': TextStyle(
      color: dark ? const Color(0xFFEED49F) : const Color(0xFF8D6E63),
    ),
    'type': TextStyle(
      color: dark ? const Color(0xFF8BD5CA) : const Color(0xFF00838F),
    ),
  };
  final spans = <TextSpan>[];
  var last = 0;
  for (final m in _token.allMatches(code)) {
    if (m.start > last) {
      spans.add(TextSpan(text: code.substring(last, m.start)));
    }
    final kind = styles.keys.firstWhere((k) => m.namedGroup(k) != null);
    spans.add(TextSpan(text: m.group(0), style: styles[kind]));
    last = m.end;
  }
  if (last < code.length) spans.add(TextSpan(text: code.substring(last)));
  return spans;
}

class CodeView extends StatelessWidget {
  const CodeView({super.key, required this.code});

  final String code;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Container(
      color: scheme.surfaceContainerLowest,
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(12),
        child: SingleChildScrollView(
          scrollDirection: Axis.horizontal,
          child: SelectableText.rich(
            TextSpan(
              style: const TextStyle(
                fontFamily: 'monospace',
                fontSize: 12.5,
                height: 1.4,
              ),
              children: highlightDart(code, scheme),
            ),
          ),
        ),
      ),
    );
  }
}

/// The Code tab's editor-like panel: always dark (as code editors usually are), with line numbers, the
/// file's path, and copy / export actions.
class CodePanel extends StatelessWidget {
  const CodePanel({
    super.key,
    required this.path,
    required this.code,
    required this.onCopy,
    required this.onExport,
  });

  final String path;
  final String code;
  final VoidCallback onCopy;
  final VoidCallback onExport;

  static const _background = Color(0xFF17181F);
  static const _header = Color(0xFF1F2029);
  static const _text = Color(0xFFE2E4EE);
  static const _muted = Color(0xFF6E7387);

  @override
  Widget build(BuildContext context) {
    final scheme = ColorScheme.fromSeed(
      seedColor: Theme.of(context).colorScheme.primary,
      brightness: Brightness.dark,
    );
    final lines = '\n'.allMatches(code).length + 1;
    const mono = TextStyle(
      fontFamily: 'monospace',
      fontSize: 12.5,
      height: 1.5,
    );
    return ClipRRect(
      borderRadius: BorderRadius.circular(20),
      child: ColoredBox(
        color: _background,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Container(
              color: _header,
              padding: const EdgeInsets.fromLTRB(16, 4, 4, 4),
              child: Row(
                children: [
                  const Icon(
                    Icons.description_outlined,
                    size: 16,
                    color: _muted,
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      path,
                      overflow: TextOverflow.ellipsis,
                      style: mono.copyWith(color: _muted, height: 1),
                    ),
                  ),
                  IconButton(
                    tooltip: 'Copy file',
                    color: _text,
                    icon: const Icon(Icons.copy_rounded, size: 20),
                    onPressed: onCopy,
                  ),
                  IconButton(
                    tooltip: 'Export Flutter project',
                    color: _text,
                    icon: const Icon(Icons.ios_share_rounded, size: 20),
                    onPressed: onExport,
                  ),
                ],
              ),
            ),
            Expanded(
              child: SingleChildScrollView(
                padding: const EdgeInsets.symmetric(vertical: 12),
                child: SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  padding: const EdgeInsets.only(right: 16),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(
                        padding: const EdgeInsets.only(left: 12, right: 12),
                        child: Text(
                          [for (var i = 1; i <= lines; i++) '$i'].join('\n'),
                          textAlign: TextAlign.right,
                          style: mono.copyWith(color: _muted),
                        ),
                      ),
                      SelectableText.rich(
                        TextSpan(
                          style: mono.copyWith(color: _text),
                          children: highlightDart(code, scheme),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
