import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';
import 'package:path_provider/path_provider.dart';
import 'package:share_plus/share_plus.dart';

import '../collect/collect_page.dart';
import '../collect/photo_collect_page.dart';
import '../export/project.dart';
import '../export/zip.dart';
import '../layout/llm_layout.dart';
import '../layout/on_device_llm.dart';
import '../handwriting/handwriting.dart';
import '../ink/ink_model.dart';
import '../ink/samples.dart';
import '../photo/photo_import.dart';
import '../photo/photo_text.dart';
import '../pipeline/pipeline.dart';
import '../recognize/onnx_recognizer.dart';
import '../render/sketch_widgets.dart';
import '../render/spec_renderer.dart';
import 'app_settings.dart';
import 'canvas/sketch_canvas.dart';
import 'canvas/sketch_controller.dart';
import 'cheat_sheet_page.dart';
import 'code_view.dart';
import 'diagnostics_page.dart';
import 'settings_page.dart';
import 'theme.dart';

/// Width from which canvas and preview sit side by side (tablets in landscape, classroom boards).
const double splitBreakpoint = 840;

/// The three views. On a phone a bottom navigation bar switches them; on a wide screen the sketch is
/// always shown and preview/code share the right-hand pane.
enum _View { sketch, preview, code }

class HomePage extends StatefulWidget {
  const HomePage({
    super.key,
    required this.settings,
    required this.handwriting,
    this.crashedIn,
  });

  final AppSettings settings;
  final HandwritingReader handwriting;

  /// The step the previous run died in (crash breadcrumbs), if any.
  final String? crashedIn;

  @override
  State<HomePage> createState() => _HomePageState();
}

class _HomePageState extends State<HomePage> {
  final controller = SketchController();
  final _onnx = OnnxStrokeRecognizer();

  /// Photos: the photo-tuned model, else the ink model (if the photo model is not installed).
  late final _photoRecognizer = FirstWorkingRecognizer([
    OnnxStrokeRecognizer(asset: photoRecognizerAsset, name: 'photo model'),
    _onnx,
  ]);
  final _deviceLlm = LlmLayoutEngine(
    OnDeviceTextGenerator(),
  ); // keeps the loaded model between converts
  PipelineResult? _result;
  Map<String, String>? _files;
  String _file = 'lib/main.dart';
  bool _converting = false;
  bool _importing = false;
  bool _handwritingMissing = false;
  bool _handwritingDismissed = false;
  bool _welcomeDismissed = false;
  bool _hasInk = false;

  /// What the loaded sample's placeholder words say (see KnownLabelsReader); null for real sketches.
  Map<InkStroke, String>? _sampleLabels;

  /// A conversion finished while the preview was not on screen: badge on the Preview tab.
  bool _unseenResult = false;
  _View _view = _View.sketch;
  late String? _crashedIn = widget.crashedIn;
  Timer? _idle;
  int _lastRevision = 0;

  AppSettings get settings => widget.settings;

  @override
  void initState() {
    super.initState();
    controller.stylusOnly = settings.stylusOnly;
    settings.addListener(_onSettings);
    controller.addListener(_onInk);
    unawaited(_checkHandwriting());
  }

  @override
  void dispose() {
    _idle?.cancel();
    settings.removeListener(_onSettings);
    controller.dispose();
    super.dispose();
  }

  Future<void> _checkHandwriting() async {
    bool ready;
    try {
      ready = await widget.handwriting.isReady();
    } on Object {
      ready =
          true; // no plugin on this platform: nothing to download, nothing to nag about
    }
    if (mounted) {
      setState(
        () => _handwritingMissing =
            !ready && widget.handwriting is! NoHandwritingReader,
      );
    }
  }

  void _onSettings() {
    controller.stylusOnly = settings.stylusOnly;
    setState(() {});
  }

  void _onInk() {
    final hasInk = controller.doc.strokes.isNotEmpty;
    if (hasInk != _hasInk) setState(() => _hasInk = hasInk);
    if (controller.revision == _lastRevision) return;
    _lastRevision = controller.revision;
    _idle?.cancel();
    if (settings.autoConvert && hasInk) {
      _idle = Timer(const Duration(milliseconds: 1500), _convert);
    }
  }

  bool get _wide => MediaQuery.sizeOf(context).width >= splitBreakpoint;

  void _show(_View v) => setState(() {
    _view = v;
    if (v == _View.preview || _wide) _unseenResult = false;
  });

  Future<void> _convert() async {
    if (_converting) return;
    setState(() => _converting = true);
    try {
      final photo = controller.photo;
      final pipeline = Pipeline(
        // Samples are machine-drawn legend shapes with squiggles for words, far from the handwriting
        // the learned model was trained on (it read the Shop sample's cards as images); the rule-based
        // recognizer reads them exactly. Real drawings and photos use the learned models.
        recognizer: !settings.useModelRecognizer || _sampleLabels != null
            ? const HeuristicStrokeRecognizer()
            : photo != null
            ? _photoRecognizer
            : _onnx,
        handwriting: switch ((photo, _sampleLabels)) {
          (final p?, _) => PhotoTextReader(p.words),
          (_, final labels?) => KnownLabelsReader(labels, widget.handwriting),
          _ => widget.handwriting,
        },
        layout: switch (settings.layoutMode) {
          'lan' => LlmLayoutEngine(LanTextGenerator(settings.lanUrl)),
          'device' => _deviceLlm,
          _ => const HeuristicLayoutEngine(),
        },
        // The first on-device call also loads the model from storage.
        layoutTimeout: Duration(
          seconds: settings.layoutMode == 'device' ? 90 : 30,
        ),
      );
      final result = await pipeline.run(controller.doc);
      controller.setOverlay(result.elements);
      setState(() {
        _result = result;
        _files = exportProject(result.spec);
        if (!_files!.containsKey(_file)) _file = 'lib/main.dart';
        _unseenResult = !_wide && _view != _View.preview;
      });
    } on Object catch (e) {
      _snack('Conversion failed: $e');
    } finally {
      if (mounted) setState(() => _converting = false);
    }
  }

  /// Convert, then show the result: photo import and samples are one step from input to app (when
  /// drawing, the user stays on the Sketch tab and a badge marks the new preview).
  Future<void> _convertAndShow() async {
    final before = _result;
    await _convert();
    if (mounted && _result != before) _show(_View.preview);
  }

  Future<void> _export() async {
    final files = _files;
    if (files == null) {
      _snack('Convert a sketch first');
      return;
    }
    const options = ExportOptions();
    final bytes = zipProject(files, rootFolder: options.packageName);
    final dir = await getTemporaryDirectory();
    final file = File('${dir.path}/${options.packageName}.zip');
    await file.writeAsBytes(bytes, flush: true);
    await SharePlus.instance.share(
      ShareParams(
        files: [XFile(file.path, mimeType: 'application/zip')],
        subject: 'Flutter project from Sketch2App',
      ),
    );
  }

  Future<void> _choosePhotoSource() async {
    final source = await showModalBottomSheet<ImageSource>(
      context: context,
      builder: (ctx) => SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(0, 0, 0, 16),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(20, 0, 20, 8),
                child: Text(
                  'Photo of a paper sketch',
                  style: Theme.of(ctx).textTheme.titleMedium,
                ),
              ),
              ListTile(
                leading: const Icon(Icons.photo_camera_outlined),
                title: const Text('Take a photo'),
                onTap: () => Navigator.pop(ctx, ImageSource.camera),
              ),
              ListTile(
                leading: const Icon(Icons.photo_library_outlined),
                title: const Text('Choose from gallery'),
                onTap: () => Navigator.pop(ctx, ImageSource.gallery),
              ),
              const _PhotoTips(),
            ],
          ),
        ),
      ),
    );
    if (source != null) await _importPhoto(source);
  }

  /// Photo of a paper sketch -> strokes on the canvas -> convert right away -> show the preview.
  Future<void> _importPhoto(ImageSource source) async {
    final XFile? file;
    try {
      file = await ImagePicker().pickImage(
        source: source,
        maxWidth: 2560,
        maxHeight: 2560,
        imageQuality: 95,
      );
    } on Object catch (e) {
      _snack('Could not open the ${source.name}: $e');
      return;
    }
    if (file == null) return;
    setState(() => _importing = true);
    try {
      final photo = await importPhoto(await file.readAsBytes());
      controller.loadPhoto(photo);
      _sampleLabels = null;
      final strokes = photo.result.ink.strokes.length;
      final ruled = photo.result.ruledLines;
      final found = [
        '$strokes strokes found',
        if (ruled > 0) '$ruled ruled lines removed',
        if (photo.ocrError != null) 'text reading unavailable',
      ].join(', ');
      _snack(
        strokes == 0
            ? 'No drawing found: try a darker pen or more light'
            : '$found. Erase stray marks on the Sketch tab if needed.',
      );
      if (strokes > 0) await _convertAndShow();
    } on Object catch (e) {
      _snack('Could not read the photo: $e');
    } finally {
      if (mounted) setState(() => _importing = false);
    }
  }

  void _loadSample(SampleSketch sample) {
    final (doc, labels) = sample.buildWithLabels();
    controller.load(doc);
    _sampleLabels = Map.identity()
      ..addAll({for (final s in controller.doc.strokes) s: ?labels[s.id]});
  }

  Future<void> _trySample() async {
    _loadSample(sampleSketches.first);
    await _convertAndShow();
  }

  void _snack(String msg) {
    if (mounted) {
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(msg)));
    }
  }

  Future<void> _downloadHandwriting() async {
    bool ok;
    try {
      ok = await widget.handwriting.prepare();
    } on Object {
      ok = false;
    }
    if (!mounted) return;
    setState(() => _handwritingMissing = !ok);
    _snack(
      ok
          ? 'Handwriting pack ready; works offline now'
          : 'Download failed; check internet',
    );
  }

  void _push(Widget page) => unawaited(
    Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => page)),
  );

  @override
  Widget build(BuildContext context) {
    final wide = _wide;
    final showConvert = _hasInk && (wide || _view == _View.sketch);
    return Scaffold(
      appBar: AppBar(
        titleSpacing: 16,
        title: const Row(
          children: [
            BrandMark(size: 30),
            SizedBox(width: 12),
            Text('Sketch2App'),
          ],
        ),
        actions: [
          IconButton(
            tooltip: 'Export Flutter project',
            icon: const Icon(Icons.ios_share_rounded),
            onPressed: _files == null ? null : _export,
          ),
          _menu(),
          const SizedBox(width: 4),
        ],
      ),
      body: Column(
        children: [
          ..._banners(),
          Expanded(child: wide ? _wideBody() : _narrowBody()),
        ],
      ),
      floatingActionButton: showConvert ? _convertButton() : null,
      bottomNavigationBar: wide
          ? null
          : NavigationBar(
              selectedIndex: _view.index,
              onDestinationSelected: (i) => _show(_View.values[i]),
              destinations: [
                const NavigationDestination(
                  icon: Icon(Icons.draw_outlined),
                  selectedIcon: Icon(Icons.draw),
                  label: 'Sketch',
                ),
                NavigationDestination(
                  icon: Badge(
                    isLabelVisible: _unseenResult,
                    child: const Icon(Icons.smartphone_outlined),
                  ),
                  selectedIcon: const Icon(Icons.smartphone),
                  label: 'Preview',
                ),
                const NavigationDestination(
                  icon: Icon(Icons.code_rounded),
                  label: 'Code',
                ),
              ],
            ),
    );
  }

  List<Widget> _banners() {
    final scheme = Theme.of(context).colorScheme;
    return [
      if (_crashedIn case final step?)
        MaterialBanner(
          backgroundColor: scheme.errorContainer,
          leading: Icon(
            Icons.warning_amber_rounded,
            color: scheme.onErrorContainer,
          ),
          content: Text(
            'The app closed unexpectedly last time, during: $step'
            '${step.startsWith('onnx') ? '. Switched to the rule-based recognizer; turn '
                      '"Learned recognizer" back on in Settings to retry.' : ''}',
            style: TextStyle(color: scheme.onErrorContainer),
          ),
          actions: [
            TextButton(
              onPressed: () => setState(() => _crashedIn = null),
              child: const Text('Dismiss'),
            ),
            TextButton(
              onPressed: () {
                setState(() => _crashedIn = null);
                _push(const DiagnosticsPage());
              },
              child: const Text('Details'),
            ),
          ],
        ),
      // Only while drawing: photos are read by OCR, which needs no download.
      if (_handwritingMissing &&
          !_handwritingDismissed &&
          _hasInk &&
          controller.photo == null &&
          (_wide || _view == _View.sketch))
        MaterialBanner(
          leading: const Icon(Icons.translate_rounded),
          content: const Text(
            'To read your handwritten labels offline, download the English handwriting pack '
            'once (~20 MB).',
          ),
          actions: [
            TextButton(
              onPressed: () => setState(() => _handwritingDismissed = true),
              child: const Text('Not now'),
            ),
            TextButton(
              onPressed: _downloadHandwriting,
              child: const Text('Download'),
            ),
          ],
        ),
    ];
  }

  Widget _convertButton() => FloatingActionButton.extended(
    onPressed: _converting ? null : _convert,
    icon: _converting
        ? SizedBox.square(
            dimension: 20,
            child: CircularProgressIndicator(
              strokeWidth: 2.5,
              color: Theme.of(context).colorScheme.onPrimary,
            ),
          )
        : const Icon(Icons.auto_awesome),
    label: Text(_converting ? 'Converting' : 'Convert'),
  );

  Widget _menu() => PopupMenuButton<String>(
    tooltip: 'More',
    onSelected: (v) {
      switch (v) {
        case 'clear':
          controller.clear();
          _sampleLabels = null;
          setState(() => _welcomeDismissed = false);
        case 'removeFrame':
          controller.removeLastFrame();
        case 'help':
          _push(const CheatSheetPage());
        case 'collect':
          _push(const CollectPage());
        case 'photoStudy':
          _push(const PhotoCollectPage());
        case 'settings':
          _push(
            SettingsPage(
              settings: settings,
              handwriting: widget.handwriting,
              recognizer: _onnx,
            ),
          );
        default:
          final sample = sampleSketches.where((s) => s.name == v).firstOrNull;
          if (sample != null) _loadSample(sample);
      }
    },
    itemBuilder: (_) => [
      _item('clear', Icons.delete_sweep_outlined, 'Clear sketch'),
      _item('removeFrame', Icons.remove_from_queue, 'Remove last screen'),
      const PopupMenuDivider(),
      for (final s in sampleSketches)
        _item(s.name, Icons.auto_awesome_mosaic_outlined, 'Sample: ${s.name}'),
      const PopupMenuDivider(),
      _item('help', Icons.help_outline_rounded, 'How to sketch'),
      _item('collect', Icons.science_outlined, 'Collect data (study mode)'),
      _item('photoStudy', Icons.photo_outlined, 'Photo study (paper sketches)'),
      _item('settings', Icons.settings_outlined, 'Settings'),
    ],
  );

  PopupMenuItem<String> _item(String value, IconData icon, String label) =>
      PopupMenuItem(
        value: value,
        child: Row(
          children: [
            Icon(icon, size: 20),
            const SizedBox(width: 14),
            Flexible(child: Text(label)),
          ],
        ),
      );

  // ------------------------------------------------------------------ sketch

  /// Drawing tools float above the canvas, centred, next to where the user draws.
  Widget _toolbar() {
    final scheme = Theme.of(context).colorScheme;
    Widget gap() => Container(
      width: 1,
      height: 24,
      margin: const EdgeInsets.symmetric(horizontal: 4),
      color: scheme.outlineVariant,
    );
    return Material(
      color: scheme.surfaceContainerHigh,
      elevation: 3,
      shadowColor: Colors.black26,
      shape: const StadiumBorder(),
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 4),
        child: ListenableBuilder(
          listenable: controller,
          builder: (context, _) => Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              _ToolButton(
                tooltip: 'Pen',
                icon: Icons.edit_outlined,
                selectedIcon: Icons.edit,
                selected: controller.tool == DrawTool.pen,
                onPressed: () => controller.setTool(DrawTool.pen),
              ),
              _ToolButton(
                tooltip: 'Eraser',
                icon: Icons.auto_fix_normal_outlined,
                selectedIcon: Icons.auto_fix_normal,
                selected: controller.tool == DrawTool.eraser,
                onPressed: () => controller.setTool(DrawTool.eraser),
              ),
              gap(),
              IconButton(
                tooltip: 'Undo',
                icon: const Icon(Icons.undo_rounded),
                onPressed: controller.canUndo ? controller.undo : null,
              ),
              IconButton(
                tooltip: 'Redo',
                icon: const Icon(Icons.redo_rounded),
                onPressed: controller.canRedo ? controller.redo : null,
              ),
              gap(),
              IconButton(
                tooltip: 'New screen',
                icon: const Icon(Icons.add_to_queue_rounded),
                onPressed: controller.addFrame,
              ),
              IconButton(
                tooltip: 'Photo of a paper sketch',
                icon: _importing
                    ? const SizedBox.square(
                        dimension: 20,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.add_a_photo_outlined),
                onPressed: _importing ? null : _choosePhotoSource,
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _sketchView() {
    final welcome = !_hasInk && controller.photo == null && !_welcomeDismissed;
    return Stack(
      children: [
        Positioned.fill(
          child: SketchCanvas(
            controller: controller,
            showOverlay: settings.debugOverlay,
            showPhoto: settings.showPhoto,
            fitPadding: const EdgeInsets.fromLTRB(16, 76, 16, 92),
          ),
        ),
        Positioned(
          top: 12,
          left: 12,
          right: 12,
          child: Center(child: _toolbar()),
        ),
        if (welcome)
          Positioned.fill(
            top: 72,
            child: Center(
              child: SingleChildScrollView(
                padding: const EdgeInsets.all(20),
                child: _WelcomeCard(
                  busy: _importing,
                  onCamera: () => _importPhoto(ImageSource.camera),
                  onGallery: () => _importPhoto(ImageSource.gallery),
                  onSample: _trySample,
                  onHelp: () => _push(const CheatSheetPage()),
                  onDraw: () => setState(() => _welcomeDismissed = true),
                ),
              ),
            ),
          ),
        if (settings.debugOverlay && _result != null)
          Positioned(
            left: 12,
            right: 12,
            bottom: 88,
            child: _Timings(result: _result!, photo: controller.photo),
          ),
      ],
    );
  }

  // ------------------------------------------------------------------ layouts

  Widget _wideBody() => Row(
    children: [
      Expanded(flex: 3, child: _sketchView()),
      const VerticalDivider(width: 1),
      Expanded(
        flex: 2,
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
              child: SegmentedButton<_View>(
                showSelectedIcon: false,
                segments: const [
                  ButtonSegment(
                    value: _View.preview,
                    icon: Icon(Icons.smartphone_outlined),
                    label: Text('Preview'),
                  ),
                  ButtonSegment(
                    value: _View.code,
                    icon: Icon(Icons.code_rounded),
                    label: Text('Code'),
                  ),
                ],
                selected: {_view == _View.code ? _View.code : _View.preview},
                onSelectionChanged: (v) => _show(v.first),
              ),
            ),
            Expanded(
              child: IndexedStack(
                index: _view == _View.code ? 1 : 0,
                children: [_previewView(), _codeView()],
              ),
            ),
          ],
        ),
      ),
    ],
  );

  Widget _narrowBody() => IndexedStack(
    index: _view.index,
    children: [_sketchView(), _previewView(), _codeView()],
  );

  // ------------------------------------------------------------------ preview

  Widget _previewView() {
    final result = _result;
    if (result == null) {
      return _EmptyState(
        icon: Icons.smartphone_outlined,
        title: 'Your app appears here',
        body:
            'Convert a sketch or a photo to get a live preview you can tap through.',
        action: _wide
            ? null
            : FilledButton.tonalIcon(
                onPressed: () => _show(_View.sketch),
                icon: const Icon(Icons.draw_outlined),
                label: const Text('Go to Sketch'),
              ),
      );
    }
    final screens = result.spec.screens.length;
    final note = _fallbackNote(result);
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
          child: Wrap(
            spacing: 8,
            runSpacing: 8,
            alignment: WrapAlignment.center,
            children: [
              _InfoChip(
                icon: Icons.layers_outlined,
                label: '$screens screen${screens == 1 ? '' : 's'}',
              ),
              _InfoChip(
                icon: Icons.timer_outlined,
                label: result.total.inMilliseconds < 1000
                    ? '${result.total.inMilliseconds} ms'
                    : '${(result.total.inMilliseconds / 1000).toStringAsFixed(1)} s',
              ),
              _InfoChip(
                icon: note != null
                    ? Icons.info_outline_rounded
                    : Icons.touch_app_outlined,
                label: note ?? 'Tap to try it',
              ),
            ],
          ),
        ),
        Expanded(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(24, 8, 24, 20),
            child: Center(
              child: _PhoneFrame(
                child: SpecPreview(key: ObjectKey(result), spec: result.spec),
              ),
            ),
          ),
        ),
      ],
    );
  }

  /// Which stage did not run as configured, in words (the debug overlay has the details).
  static String? _fallbackNote(PipelineResult r) {
    for (final t in r.timings) {
      if (t.stage == 'handwriting' && t.error != null) return 'Labels not read';
      if (t.fellBack && t.stage == 'recognize') return 'Rule-based recognizer';
      if (t.fellBack && t.stage == 'layout') return 'Rule-based layout';
    }
    return null;
  }

  // ------------------------------------------------------------------ code

  Widget _codeView() {
    final files = _files;
    if (files == null) {
      return _EmptyState(
        icon: Icons.code_rounded,
        title: 'Flutter code appears here',
        body:
            'Every conversion also writes a complete Flutter project. Export it as a zip and open it in '
            'Android Studio or VS Code.',
        action: _wide
            ? null
            : FilledButton.tonalIcon(
                onPressed: () => _show(_View.sketch),
                icon: const Icon(Icons.draw_outlined),
                label: const Text('Go to Sketch'),
              ),
      );
    }
    final paths = files.keys
        .where(
          (p) =>
              p.startsWith('lib/') ||
              p == 'pubspec.yaml' ||
              p == 'ui_spec.json',
        )
        .toList();
    final code = files[_file] ?? '';
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SizedBox(
          height: 56,
          child: ListView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.fromLTRB(16, 10, 16, 6),
            children: [
              for (final p in paths)
                Padding(
                  padding: const EdgeInsets.only(right: 8),
                  child: ChoiceChip(
                    label: Text(p.split('/').last),
                    tooltip: p,
                    selected: p == _file,
                    showCheckmark: false,
                    onSelected: (_) => setState(() => _file = p),
                  ),
                ),
            ],
          ),
        ),
        Expanded(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(12, 4, 12, 12),
            child: CodePanel(
              path: _file,
              code: code,
              onCopy: () {
                unawaited(Clipboard.setData(ClipboardData(text: code)));
                _snack('Copied ${_file.split('/').last}');
              },
              onExport: _export,
            ),
          ),
        ),
      ],
    );
  }
}

// -------------------------------------------------------------------- widgets

class _ToolButton extends StatelessWidget {
  const _ToolButton({
    required this.tooltip,
    required this.icon,
    required this.selectedIcon,
    required this.selected,
    required this.onPressed,
  });

  final String tooltip;
  final IconData icon;
  final IconData selectedIcon;
  final bool selected;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return IconButton(
      tooltip: tooltip,
      isSelected: selected,
      icon: Icon(icon),
      selectedIcon: Icon(selectedIcon),
      style: IconButton.styleFrom(
        backgroundColor: selected ? scheme.primaryContainer : null,
        foregroundColor: selected ? scheme.onPrimaryContainer : null,
      ),
      onPressed: onPressed,
    );
  }
}

/// First run, empty canvas: the headline feature (a photo of a paper sketch) up front.
class _WelcomeCard extends StatelessWidget {
  const _WelcomeCard({
    required this.busy,
    required this.onCamera,
    required this.onGallery,
    required this.onSample,
    required this.onHelp,
    required this.onDraw,
  });

  final bool busy;
  final VoidCallback onCamera;
  final VoidCallback onGallery;
  final VoidCallback onSample;
  final VoidCallback onHelp;
  final VoidCallback onDraw;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    return ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 360),
      child: Material(
        color: scheme.surfaceContainerLowest,
        elevation: 6,
        shadowColor: Colors.black26,
        borderRadius: BorderRadius.circular(28),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(24, 28, 24, 16),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Center(child: BrandMark(size: 56)),
              const SizedBox(height: 18),
              Text(
                'Paper sketch to working app',
                textAlign: TextAlign.center,
                style: theme.textTheme.headlineSmall,
              ),
              const SizedBox(height: 8),
              Text(
                'Photograph a wireframe drawn on paper, or draw one right here. '
                'Everything runs on your phone.',
                textAlign: TextAlign.center,
                style: theme.textTheme.bodyMedium?.copyWith(
                  color: scheme.onSurfaceVariant,
                ),
              ),
              const SizedBox(height: 24),
              FilledButton.icon(
                onPressed: busy ? null : onCamera,
                icon: busy
                    ? const SizedBox.square(
                        dimension: 18,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.photo_camera_outlined),
                label: Text(busy ? 'Reading the photo' : 'Take a photo'),
              ),
              const SizedBox(height: 10),
              FilledButton.tonalIcon(
                onPressed: busy ? null : onGallery,
                icon: const Icon(Icons.photo_library_outlined),
                label: const Text('Choose from gallery'),
              ),
              const SizedBox(height: 10),
              OutlinedButton.icon(
                onPressed: busy ? null : onDraw,
                icon: const Icon(Icons.gesture_rounded),
                label: const Text('Draw on the canvas'),
              ),
              const SizedBox(height: 8),
              Wrap(
                alignment: WrapAlignment.center,
                crossAxisAlignment: WrapCrossAlignment.center,
                children: [
                  TextButton(
                    onPressed: busy ? null : onSample,
                    child: const Text('Try a sample'),
                  ),
                  Text('·', style: TextStyle(color: scheme.outline)),
                  TextButton(
                    onPressed: onHelp,
                    child: const Text('How to sketch'),
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _PhotoTips extends StatelessWidget {
  const _PhotoTips();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Container(
      margin: const EdgeInsets.fromLTRB(20, 8, 20, 0),
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: theme.colorScheme.surfaceContainerHigh,
        borderRadius: BorderRadius.circular(16),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(
            Icons.lightbulb_outline_rounded,
            size: 20,
            color: theme.colorScheme.primary,
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Text(
              'Plain or ruled paper, a dark pen, even light, photo from straight above. '
              'Draw a phone outline around each screen when there are several.',
              style: theme.textTheme.bodySmall,
            ),
          ),
        ],
      ),
    );
  }
}

class _EmptyState extends StatelessWidget {
  const _EmptyState({
    required this.icon,
    required this.title,
    required this.body,
    this.action,
  });

  final IconData icon;
  final String title;
  final String body;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final scheme = theme.colorScheme;
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(32),
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 340),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Container(
                width: 88,
                height: 88,
                decoration: BoxDecoration(
                  color: scheme.primaryContainer,
                  shape: BoxShape.circle,
                ),
                child: Icon(icon, size: 40, color: scheme.onPrimaryContainer),
              ),
              const SizedBox(height: 20),
              Text(
                title,
                textAlign: TextAlign.center,
                style: theme.textTheme.titleLarge,
              ),
              const SizedBox(height: 8),
              Text(
                body,
                textAlign: TextAlign.center,
                style: theme.textTheme.bodyMedium?.copyWith(
                  color: scheme.onSurfaceVariant,
                ),
              ),
              if (action case final a?) ...[const SizedBox(height: 20), a],
            ],
          ),
        ),
      ),
    );
  }
}

class _InfoChip extends StatelessWidget {
  const _InfoChip({required this.icon, required this.label});

  final IconData icon;
  final String label;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: theme.colorScheme.surfaceContainerHigh,
        borderRadius: BorderRadius.circular(20),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 16, color: theme.colorScheme.primary),
          const SizedBox(width: 6),
          Text(label, style: theme.textTheme.labelMedium),
        ],
      ),
    );
  }
}

/// A phone around the live preview: dark bezel, rounded screen and a status bar in the generated app's
/// colours, so the preview reads as an app rather than a widget.
class _PhoneFrame extends StatelessWidget {
  const _PhoneFrame({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    final app = sketchTheme();
    return AspectRatio(
      aspectRatio: 9 / 19.5,
      child: DecoratedBox(
        decoration: BoxDecoration(
          color: const Color(0xFF16171C),
          borderRadius: BorderRadius.circular(44),
          // Keeps the bezel visible on the dark theme's background.
          border: Border.all(
            color: Theme.of(context).colorScheme.outlineVariant,
          ),
          boxShadow: const [
            BoxShadow(
              color: Color(0x33000000),
              blurRadius: 28,
              offset: Offset(0, 14),
            ),
          ],
        ),
        child: Padding(
          padding: const EdgeInsets.all(9),
          child: ClipRRect(
            borderRadius: BorderRadius.circular(36),
            child: ColoredBox(
              color: app.colorScheme.surface,
              child: Column(
                children: [
                  _StatusBar(color: app.colorScheme.onSurface),
                  Expanded(child: child),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

class _StatusBar extends StatelessWidget {
  const _StatusBar({required this.color});

  final Color color;

  @override
  Widget build(BuildContext context) {
    final style = TextStyle(
      color: color,
      fontSize: 12,
      fontWeight: FontWeight.w600,
    );
    return SizedBox(
      height: 30,
      child: Stack(
        alignment: Alignment.center,
        children: [
          Container(
            width: 12,
            height: 12,
            decoration: const BoxDecoration(
              color: Color(0xFF16171C),
              shape: BoxShape.circle,
            ),
          ),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 22),
            child: Row(
              children: [
                Text('9:41', style: style),
                const Spacer(),
                Icon(Icons.signal_cellular_alt_rounded, size: 13, color: color),
                const SizedBox(width: 3),
                Icon(Icons.wifi_rounded, size: 13, color: color),
                const SizedBox(width: 3),
                Icon(Icons.battery_full_rounded, size: 13, color: color),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Per-stage latency chips (debug overlay).
class _Timings extends StatelessWidget {
  const _Timings({required this.result, this.photo});
  final PipelineResult result;
  final PhotoSketch? photo;

  @override
  Widget build(BuildContext context) => Wrap(
    spacing: 6,
    runSpacing: 6,
    children: [
      if (photo case final p?)
        for (final k in ['decode', 'vectorize', 'ocr'])
          Chip(
            visualDensity: VisualDensity.compact,
            label: Text('photo $k ${(p.micros[k] ?? 0) ~/ 1000} ms'),
          ),
      for (final t in result.timings)
        Chip(
          visualDensity: VisualDensity.compact,
          backgroundColor: t.fellBack || t.error != null
              ? Colors.amber.shade100
              : null,
          label: Text('$t'),
        ),
      Chip(
        visualDensity: VisualDensity.compact,
        label: Text('total ${result.total.inMilliseconds} ms'),
      ),
    ],
  );
}
