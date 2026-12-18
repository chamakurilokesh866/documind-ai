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
  const VoiceCallPage({super.key, required this.controller, this.autostart = true});

  final AppController controller;
  final bool autostart;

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
  bool _captions = true;
  bool _alive = true;
  bool _micReady = false;
  String _caption = '';
  int _gen = 0;

  @override
  void initState() {
    super.initState();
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

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    final ink = dark ? const Color(0xFFECECEC) : const Color(0xFF0D0D0D);
    final canvas = dark ? const Color(0xFF212121) : Colors.white;
    return Scaffold(
      backgroundColor: canvas,
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(20, 12, 20, 16),
          child: Column(
            children: [
              Text('Documind', style: TextStyle(letterSpacing: 2.2, fontWeight: FontWeight.w600, color: ink)),
              Expanded(
                child: AnimatedBuilder(
                  animation: _clock,
                  builder: (context, _) => CustomPaint(
                    painter: _OrbPainter(t: _clock.value, state: _state, ink: ink),
                    child: const SizedBox.expand(),
                  ),
                ),
              ),
              Text(_state, key: const Key('voice-state'), style: Theme.of(context).textTheme.headlineMedium),
              const SizedBox(height: 8),
              if (_captions)
                Text(_caption, key: const Key('voice-caption'), textAlign: TextAlign.center, maxLines: 4, overflow: TextOverflow.ellipsis),
              const SizedBox(height: 12),
              DropdownButtonFormField<String>(
                initialValue: _language,
                decoration: const InputDecoration(labelText: 'Language'),
                items: [for (final item in _languages) DropdownMenuItem(value: item.$1, child: Text(item.$2))],
                onChanged: (value) => setState(() => _language = value ?? 'auto'),
              ),
              const SizedBox(height: 8),
              DropdownButtonFormField<String>(
                initialValue: _voice,
                decoration: const InputDecoration(labelText: 'Voice'),
                items: [
                  const DropdownMenuItem(value: 'auto', child: Text('Auto voice')),
                  for (final voice in _voices)
                    DropdownMenuItem(value: voice['id']?.toString(), child: Text(voice['label']?.toString() ?? '')),
                ],
                onChanged: (value) => setState(() => _voice = value ?? 'auto'),
              ),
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
              const SizedBox(height: 12),
              Wrap(
                alignment: WrapAlignment.center,
                spacing: 8,
                runSpacing: 8,
                children: [
                  OutlinedButton(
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
                    child: Text(_muted ? 'Unmute' : 'Mute'),
                  ),
                  OutlinedButton(onPressed: _interrupt, child: const Text('Stop speaking')),
                  OutlinedButton(
                    onPressed: () => setState(() => _captions = !_captions),
                    child: Text(_captions ? 'Hide captions' : 'Captions'),
                  ),
                  FilledButton(
                    key: const Key('end-call'),
                    onPressed: () => Navigator.of(context).pop(),
                    child: const Text('End call'),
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
  _OrbPainter({required this.t, required this.state, required this.ink});
  final double t;
  final String state;
  final Color ink;

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    final pulse = state == 'Muted' ? 0.0 : sin(t * pi * 2);
    final radius = 72 + (state == 'Speaking' ? 16 : 8) * pulse;
    final ring = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2
      ..color = ink.withValues(alpha: 0.9);
    canvas.drawCircle(center, radius, ring);
    final dots = state == 'Thinking' ? 16 : 26;
    final fill = Paint()..color = ink.withValues(alpha: state == 'Muted' ? 0.35 : 0.8);
    for (var i = 0; i < dots; i++) {
      final angle = (i / dots) * pi * 2 + t * (state == 'Thinking' ? 4 : 1.2);
      final orbit = radius + 18 + (state == 'Speaking' ? 8 * sin(t * pi * 4 + i) : 0);
      canvas.drawCircle(center + Offset(cos(angle), sin(angle)) * orbit, state == 'Muted' ? 1.4 : 2.2, fill);
    }
  }

  @override
  bool shouldRepaint(_OrbPainter old) => old.t != t || old.state != state || old.ink != ink;
}
