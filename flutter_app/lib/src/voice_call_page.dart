import 'dart:async';
import 'dart:math';

import 'package:audioplayers/audioplayers.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:material_ui/material_ui.dart';
import 'package:speech_to_text/speech_to_text.dart';

import 'controller.dart';

/// Full-screen voice call. Listens, asks Documind, then speaks.
/// If the microphone or neural audio is unavailable, it says so and
/// keeps the call screen usable.
class VoiceCallPage extends StatefulWidget {
  const VoiceCallPage({
    super.key,
    required this.controller,
    this.autostart = true,
    this.previewState,
  });

  final AppController controller;
  final bool autostart;
  final String? previewState;

  @override
  State<VoiceCallPage> createState() => _VoiceCallPageState();
}

class _VoiceCallPageState extends State<VoiceCallPage> with SingleTickerProviderStateMixin {
  static const _languages = <(String, String)>[
    ('auto', 'Auto'),
    ('te', 'Telugu'),
    ('hi', 'Hindi'),
    ('ta', 'Tamil'),
    ('kn', 'Kannada'),
    ('ml', 'Malayalam'),
    ('bn', 'Bengali'),
    ('mr', 'Marathi'),
    ('gu', 'Gujarati'),
    ('pa', 'Punjabi'),
    ('ur', 'Urdu'),
    ('en', 'English · India'),
    ('en-US', 'English · US'),
    ('en-GB', 'English · UK'),
    ('de', 'German'),
    ('es', 'Spanish'),
    ('fr', 'French'),
    ('it', 'Italian'),
    ('pt', 'Portuguese'),
    ('ar', 'Arabic'),
    ('ja', 'Japanese'),
    ('ko', 'Korean'),
    ('zh', 'Mandarin'),
  ];

  late final AnimationController _clock = AnimationController(
    vsync: this,
    duration: const Duration(seconds: 4),
  )..repeat();
  final _speech = SpeechToText();
  final _player = AudioPlayer();
  final _device = FlutterTts();
  final _typed = TextEditingController();
  String _state = 'Listening';
  String _language = 'auto';
  String _voice = 'auto';
  List<Map<String, dynamic>> _voices = const [];
  bool _muted = false;
  bool _captions = false;
  bool _alive = true;
  bool _micReady = false;
  String _caption = '';
  int _gen = 0;
  double _level = 0;

  @override
  void initState() {
    super.initState();
    if (widget.previewState != null) _state = widget.previewState!;
    _boot();
  }

  Future<void> _boot() async {
    try {
      final data = await widget.controller.client.getJson('/api/voice/catalog');
      final voices = data['voices'];
      if (voices is List && mounted) {
        setState(() {
          _voices = voices.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();
        });
      }
    } catch (_) {
      // The picker still has Auto and the language list.
    }
    try {
      _micReady = await _speech.initialize();
    } catch (_) {
      _micReady = false;
    }
    if (!mounted || !widget.autostart) return;
    _loop();
  }

  @override
  void dispose() {
    _alive = false;
    _gen++;
    _clock.dispose();
    _typed.dispose();
    unawaited(_player.stop().catchError((_) {}));
    unawaited(_device.stop().catchError((_) {}));
    unawaited(_speech.stop().catchError((_) => false));
    super.dispose();
  }

  String get _locale {
    const locales = {
      'te': 'te_IN', 'hi': 'hi_IN', 'ta': 'ta_IN', 'kn': 'kn_IN', 'ml': 'ml_IN',
      'bn': 'bn_IN', 'mr': 'mr_IN', 'gu': 'gu_IN', 'pa': 'pa_IN', 'ur': 'ur_PK',
      'en': 'en_IN', 'en-US': 'en_US', 'en-GB': 'en_GB', 'de': 'de_DE', 'es': 'es_ES',
      'fr': 'fr_FR', 'it': 'it_IT', 'pt': 'pt_BR', 'ar': 'ar_SA', 'ja': 'ja_JP',
      'ko': 'ko_KR', 'zh': 'zh_CN',
    };
    return locales[_language] ?? 'en_IN';
  }

  Future<void> _loop() async {
    while (_alive && !_muted) {
      setState(() => _state = 'Listening');
      final heard = await _listen();
      if (!_alive || _muted) return;
      if (heard.trim().isEmpty) {
        setState(() => _caption = _micReady
            ? 'I didn’t catch that. Try again.'
            : 'Microphone isn’t available. Type a line below.');
        await Future<void>.delayed(const Duration(milliseconds: 600));
        if (!_micReady) return;
        continue;
      }
      setState(() {
        _state = 'Thinking';
        _caption = heard;
      });
      await widget.controller.ask(heard, spoken: true);
      if (!_alive) return;
      final answer = widget.controller.activeChat?.turns.last.content ?? '';
      setState(() => _state = 'Speaking');
      if (_captions) setState(() => _caption = answer);
      await _speak(answer);
    }
  }

  Future<String> _listen() async {
    if (!_micReady) return '';
    final done = Completer<String>();
    await _speech.listen(
      onResult: (result) {
        if (mounted && _captions) setState(() => _caption = result.recognizedWords);
        if (result.finalResult && !done.isCompleted) done.complete(result.recognizedWords);
      },
      onSoundLevelChange: (raw) {
        final next = ((raw + 2) / 14).clamp(0.0, 1.0);
        _level = _level * 0.55 + next * 0.45;
      },
      listenOptions: SpeechListenOptions(
        localeId: _locale,
        listenFor: const Duration(seconds: 8),
        pauseFor: const Duration(seconds: 2),
      ),
    );
    return done.future.timeout(const Duration(seconds: 10), onTimeout: () async {
      await _speech.stop();
      return _caption;
    });
  }

  Future<void> _speak(String text) async {
    final mine = ++_gen;
    final choice = _voice == 'auto' && _language != 'auto' ? _language : _voice;
    final clip = await widget.controller.client.speak(text, voice: choice);
    if (!_alive || mine != _gen) return;
    if (!clip.fallback && clip.audio != null) {
      try {
        final finished = Completer<void>();
        final sub = _player.onPlayerComplete.listen((_) {
          if (!finished.isCompleted) finished.complete();
        });
        await _player.play(BytesSource(clip.audio!));
        await finished.future.timeout(const Duration(seconds: 40), onTimeout: () {});
        await sub.cancel();
        return;
      } catch (_) {
        // Neural audio could not play. Fall through to the device voice.
      }
    }
    try {
      await _device.setLanguage(clip.locale.replaceAll('-', '_'));
      await _device.awaitSpeakCompletion(true);
      await _device.speak(clip.spoken);
    } catch (_) {
      // Device speech is missing on this platform. The transcript is already saved.
    }
  }

  void _interrupt() {
    _gen++;
    unawaited(_player.stop());
    unawaited(_device.stop());
    unawaited(_speech.stop());
    if (_alive && !_muted) _loop();
  }

  String get _languageLabel =>
      _languages.firstWhere((item) => item.$1 == _language, orElse: () => _languages.first).$2;

  String get _voiceLabel {
    if (_voice == 'auto') return 'Auto voice';
    for (final voice in _voices) {
      if (voice['id']?.toString() == _voice) return voice['label']?.toString() ?? 'Voice';
    }
    return 'Auto voice';
  }

  void _openPicker() {
    final dark = Theme.of(context).brightness == Brightness.dark;
    showModalBottomSheet<void>(
      context: context,
      backgroundColor: dark ? const Color(0xFF212121) : Colors.white,
      shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(22))),
      builder: (sheetContext) {
        return StatefulBuilder(
          builder: (sheetContext, setSheet) {
            return Padding(
              padding: EdgeInsets.fromLTRB(20, 12, 20, 16 + MediaQuery.paddingOf(sheetContext).bottom),
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  Center(
                    child: Container(
                      width: 36,
                      height: 4,
                      margin: const EdgeInsets.only(bottom: 12),
                      decoration: BoxDecoration(
                        color: dark ? const Color(0xFF424242) : const Color(0xFFE5E5E5),
                        borderRadius: BorderRadius.circular(4),
                      ),
                    ),
                  ),
                  Text('Language and voice', style: Theme.of(sheetContext).textTheme.titleMedium),
                  const SizedBox(height: 12),
                  DropdownButtonFormField<String>(
                    initialValue: _language,
                    decoration: const InputDecoration(labelText: 'Language'),
                    items: [for (final item in _languages) DropdownMenuItem(value: item.$1, child: Text(item.$2))],
                    onChanged: (value) {
                      setState(() => _language = value ?? 'auto');
                      setSheet(() {});
                    },
                  ),
                  const SizedBox(height: 8),
                  DropdownButtonFormField<String>(
                    initialValue: _voice,
                    decoration: const InputDecoration(labelText: 'Voice'),
                    items: [
                      const DropdownMenuItem(value: 'auto', child: Text('Auto voice')),
                      for (final voice in _voices.where((v) => v['id'] != null))
                        DropdownMenuItem(value: voice['id']?.toString(), child: Text(voice['label']?.toString() ?? '')),
                    ],
                    onChanged: (value) {
                      setState(() => _voice = value ?? 'auto');
                      setSheet(() {});
                    },
                  ),
                ],
              ),
            );
          },
        );
      },
    );
  }

  Widget _dockButton({
    required IconData icon,
    required String tooltip,
    required VoidCallback onPressed,
    bool active = false,
    bool hot = false,
    bool danger = false,
    Key? key,
  }) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    final Color bg;
    final Color fg;
    if (danger) {
      bg = const Color(0xFFD32F2F);
      fg = Colors.white;
    } else if (active) {
      bg = dark ? const Color(0xFFECECEC) : const Color(0xFF0D0D0D);
      fg = dark ? const Color(0xFF0D0D0D) : Colors.white;
    } else {
      bg = dark ? const Color(0xFF2F2F2F) : const Color(0xFFF4F4F4);
      fg = dark ? const Color(0xFFECECEC) : const Color(0xFF0D0D0D);
    }
    return IconButton(
      key: key,
      tooltip: tooltip,
      onPressed: onPressed,
      style: IconButton.styleFrom(
        backgroundColor: bg,
        foregroundColor: fg,
        fixedSize: const Size(58, 58),
        shape: CircleBorder(
          side: BorderSide(
            color: hot ? (dark ? Colors.white : const Color(0xFF0D0D0D)) : Colors.transparent,
            width: hot ? 2 : 0,
          ),
        ),
      ),
      icon: Icon(icon),
    );
  }

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    final ink = dark ? const Color(0xFFECECEC) : const Color(0xFF0D0D0D);
    final canvas = dark ? const Color(0xFF212121) : Colors.white;
    return Scaffold(
      backgroundColor: canvas,
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(18, 8, 18, 12),
          child: Column(
            children: [
              Row(
                children: [
                  Text('Documind', style: TextStyle(letterSpacing: 2.2, fontWeight: FontWeight.w600, color: ink)),
                  const Spacer(),
                  TextButton.icon(
                    onPressed: _openPicker,
                    icon: const Icon(Icons.tune_rounded, size: 16),
                    label: Text('$_languageLabel · $_voiceLabel'),
                    style: TextButton.styleFrom(
                      foregroundColor: ink,
                      backgroundColor: dark ? const Color(0xFF2F2F2F) : const Color(0xFFF4F4F4),
                      shape: const StadiumBorder(),
                      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                    ),
                  ),
                ],
              ),
              Expanded(
                child: Stack(
                  alignment: Alignment.center,
                  children: [
                    AnimatedBuilder(
                      animation: _clock,
                      builder: (context, _) => CustomPaint(
                        painter: _OrbPainter(t: _clock.value, state: _state, dark: dark, level: _level),
                        child: const SizedBox.expand(),
                      ),
                    ),
                    if (_captions && _caption.isNotEmpty)
                      Positioned(
                        left: 8,
                        right: 8,
                        bottom: 8,
                        child: Text(
                          _caption,
                          key: const Key('voice-caption'),
                          textAlign: TextAlign.center,
                          maxLines: 3,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                  ],
                ),
              ),
              Text(_state, key: const Key('voice-state'), style: Theme.of(context).textTheme.titleLarge),
              if (!_micReady) ...[
                const SizedBox(height: 8),
                TextField(
                  controller: _typed,
                  decoration: const InputDecoration(hintText: 'Type what you would say'),
                  onSubmitted: (value) async {
                    if (value.trim().isEmpty) return;
                    _typed.clear();
                    setState(() => _state = 'Thinking');
                    await widget.controller.ask(value.trim(), spoken: true);
                    final answer = widget.controller.activeChat?.turns.last.content ?? '';
                    setState(() {
                      _state = 'Speaking';
                      _caption = answer;
                    });
                    await _speak(answer);
                    if (mounted) setState(() => _state = 'Listening');
                  },
                ),
              ],
              const SizedBox(height: 18),
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: [
                  _dockButton(
                    icon: Icons.closed_caption_rounded,
                    tooltip: 'Captions',
                    active: _captions,
                    onPressed: () => setState(() => _captions = !_captions),
                  ),
                  const SizedBox(width: 16),
                  _dockButton(
                    icon: _muted ? Icons.mic_off_rounded : Icons.mic_rounded,
                    tooltip: _muted ? 'Unmute' : 'Mute',
                    active: _muted,
                    onPressed: () {
                      setState(() => _muted = !_muted);
                      if (_muted) {
                        _gen++;
                        unawaited(_player.stop());
                        unawaited(_speech.stop());
                        setState(() => _state = 'Muted');
                      } else {
                        _loop();
                      }
                    },
                  ),
                  const SizedBox(width: 16),
                  _dockButton(
                    icon: Icons.front_hand_rounded,
                    tooltip: 'Stop speaking',
                    hot: _state == 'Speaking',
                    onPressed: _interrupt,
                  ),
                  const SizedBox(width: 16),
                  _dockButton(
                    key: const Key('end-call'),
                    icon: Icons.close_rounded,
                    tooltip: 'End call',
                    danger: true,
                    onPressed: () => Navigator.of(context).pop(),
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

class _OrbPainter extends CustomPainter {
  _OrbPainter({required this.t, required this.state, required this.dark, required this.level});
  final double t;
  final String state;
  final bool dark;
  final double level;

  double get _energy {
    final live = level.clamp(0.0, 1.0);
    final fallback = switch (state) {
      'Speaking' => 0.5 + 0.38 * sin(t * pi * 2 * 6).abs() * sin(t * pi * 2 * 3.4).abs(),
      'Thinking' => 0.24 + 0.14 * sin(t * pi * 2 * 2),
      'Muted' => 0.05,
      _ => 0.16 + 0.1 * sin(t * pi * 2),
    };
    if (state == 'Muted') return 0.05;
    return (live > 0.08 ? live * 0.72 + fallback * 0.28 : fallback).clamp(0.0, 1.0);
  }

  Path _blob(Offset center, double base, double energy, double spin, int harmonics) {
    final path = Path();
    const steps = 100;
    for (var i = 0; i <= steps; i++) {
      final angle = (i / steps) * pi * 2;
      var wobble = 0.0;
      for (var h = 1; h <= harmonics; h++) {
        wobble += sin(angle * h + t * pi * 2 * (0.8 + h * 0.35) + spin) * (energy * base * 0.2 / h);
        wobble += cos(angle * (h + 0.5) - t * pi * 2 * 0.5) * (energy * base * 0.07 / h);
      }
      final radius = base + wobble;
      final point = center + Offset(cos(angle) * radius, sin(angle) * radius * 0.93);
      if (i == 0) {
        path.moveTo(point.dx, point.dy);
      } else {
        path.lineTo(point.dx, point.dy);
      }
    }
    path.close();
    return path;
  }

  List<Color> get _colors => switch (state) {
        'Muted' => const [Color(0xFF5B6B80), Color(0xFF3D4C63), Color(0xFF7D8DA3), Color(0xFF2A3648)],
        'Thinking' => const [Color(0xFF22D3EE), Color(0xFF4F46E5), Color(0xFF7C3AED), Color(0xFF312E81)],
        'Speaking' => const [Color(0xFF22D3EE), Color(0xFF2563EB), Color(0xFF7C3AED), Color(0xFFE879F9)],
        _ => const [Color(0xFF67E8F9), Color(0xFF22D3EE), Color(0xFF38BDF8), Color(0xFF6366F1)],
      };

  void _swirl(Canvas canvas, Offset center, double base, double energy, double spin, int harmonics, double turn, double alpha) {
    final colors = _colors;
    final path = _blob(center, base, energy, spin, harmonics);
    canvas.save();
    canvas.clipPath(path);
    canvas.translate(center.dx, center.dy);
    canvas.rotate(turn);
    final span = base * 1.8;
    final wash = Paint()
      ..shader = LinearGradient(
        begin: const Alignment(-1, -0.4),
        end: const Alignment(1, 0.6),
        colors: colors,
      ).createShader(Rect.fromCircle(center: Offset.zero, radius: span))
      ..color = Colors.white.withValues(alpha: alpha);
    canvas.drawRect(Rect.fromCircle(center: Offset.zero, radius: span * 2), wash);
    final glow = Paint()
      ..shader = RadialGradient(
        center: const Alignment(-0.25, -0.32),
        radius: 0.9,
        colors: [Colors.white.withValues(alpha: 0.85), colors[0], colors[0].withValues(alpha: 0)],
        stops: const [0, 0.28, 1],
      ).createShader(Rect.fromCircle(center: Offset.zero, radius: base));
    canvas.drawCircle(Offset.zero, base, glow);
    canvas.restore();
  }

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    final energy = _energy;
    final dim = state == 'Muted' ? 0.42 : 1.0;
    final base = (state == 'Muted' ? 78.0 : 92.0) + energy * 18;
    final spin = state == 'Thinking' ? t * pi * 4 : t * pi * 2;
    final harmonics = state == 'Speaking' ? 6 : 4;
    canvas.drawPath(
      _blob(center, base * 1.2, energy * 0.65, spin, 3),
      Paint()
        ..color = _colors[0].withValues(alpha: 0.45 * dim)
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 36),
    );
    _swirl(canvas, center, base, energy, spin + 0.15, harmonics, spin * 0.45, 0.96 * dim);
    canvas.saveLayer(Offset.zero & size, Paint()..blendMode = BlendMode.screen);
    _swirl(canvas, center + const Offset(8, 10), base * 0.76, energy * 1.1, spin + 1.2, 5, -spin * 0.8, 0.55 * dim);
    canvas.restore();
    canvas.drawPath(
      _blob(center + Offset(-base * 0.16, -base * 0.22), base * 0.3, energy * 0.35, spin + 2, 2),
      Paint()
        ..color = const Color(0xFFF4FEFF).withValues(alpha: 0.55 * dim)
        ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 14),
    );
  }

  @override
  bool shouldRepaint(_OrbPainter old) =>
      old.t != t || old.state != state || old.dark != dark || old.level != level;
}
