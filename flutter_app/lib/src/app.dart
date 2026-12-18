import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'controller.dart';
import 'shell.dart';
import 'store.dart';
import 'theme.dart';

class DocumindApp extends StatefulWidget {
  const DocumindApp({super.key, this.controller});

  /// Injected in tests. Production boots from shared preferences.
  final AppController? controller;

  @override
  State<DocumindApp> createState() => _DocumindAppState();
}

class _DocumindAppState extends State<DocumindApp> {
  AppController? _owned;

  AppController? get _controller => widget.controller ?? _owned;

  @override
  void initState() {
    super.initState();
    if (widget.controller == null) {
      _boot();
    }
  }

  Future<void> _boot() async {
    final prefs = await SharedPreferences.getInstance();
    if (!mounted) return;
    setState(() => _owned = AppController(store: PrefsStore(prefs)));
  }

  @override
  void dispose() {
    _owned?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final controller = _controller;
    if (controller == null) {
      return MaterialApp(
        debugShowCheckedModeBanner: false,
        theme: DocumindTheme.light(),
        home: const Scaffold(body: Center(child: CircularProgressIndicator())),
      );
    }
    return _Root(controller: controller);
  }
}

class _Root extends StatefulWidget {
  const _Root({required this.controller});
  final AppController controller;

  @override
  State<_Root> createState() => _RootState();
}

class _RootState extends State<_Root> {
  late ThemeMode _mode = widget.controller.themeMode;

  @override
  void initState() {
    super.initState();
    widget.controller.addListener(_syncTheme);
  }

  @override
  void dispose() {
    widget.controller.removeListener(_syncTheme);
    super.dispose();
  }

  void _syncTheme() {
    if (widget.controller.themeMode != _mode && mounted) {
      setState(() => _mode = widget.controller.themeMode);
    }
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Documind',
      debugShowCheckedModeBanner: false,
      theme: DocumindTheme.light(),
      darkTheme: DocumindTheme.dark(),
      themeMode: _mode,
      themeAnimationDuration: const Duration(milliseconds: 400),
      themeAnimationCurve: Curves.easeOutCubic,
      home: DocumindShell(controller: widget.controller),
    );
  }
}
