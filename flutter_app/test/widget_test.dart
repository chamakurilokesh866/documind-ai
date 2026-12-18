import 'dart:typed_data';

import 'package:documind/src/app.dart';
import 'package:documind/src/client.dart';
import 'package:documind/src/controller.dart';
import 'package:documind/src/markdown_view.dart';
import 'package:documind/src/models.dart';
import 'package:documind/src/sse.dart';
import 'package:documind/src/store.dart';
import 'package:documind/src/voice_call_page.dart';
import 'package:documind/src/widgets.dart';
import 'package:material_ui/material_ui.dart';
import 'package:flutter_test/flutter_test.dart';

class FakeClient implements DocumindClient {
  FakeClient({this.failHealth = false});

  final bool failHealth;

  @override
  String baseUrl = kDefaultApiBase;

  @override
  String? cookie;

  @override
  Future<Map<String, dynamic>> getJson(String path) async {
    if (path.startsWith('/api/health')) {
      if (failHealth) {
        throw ApiException(
          'Documind is waking up. Free servers sleep when nobody is using them.',
          waking: true,
        );
      }
      return {
        'status': 'ok',
        'version': 'v16',
        'features': {
          'ai_configured': true,
          'language_options': [
            {'code': 'en', 'name': 'English', 'native': 'English'},
            {'code': 'hi', 'name': 'Hindi', 'native': 'हिन्दी'},
          ],
        },
      };
    }
    if (path.startsWith('/api/sources')) return {'uploads': []};
    return {};
  }

  @override
  Future<Map<String, dynamic>> postJson(String path, Map<String, dynamic> body) async => {};

  @override
  Future<Map<String, dynamic>> deleteJson(String path) async => {'ok': true};

  @override
  Stream<SseEvent> postSse(String path, Map<String, dynamic> body) async* {
    expect(body['question'], 'Explain photosynthesis simply');
    expect(body['model'], 'auto');
    yield const SseEvent('meta', {'active_agent': 'Documind-1B', 'intent': 'conversation'});
    yield const SseEvent('delta', {'text': 'Photosynthesis turns light into sugar inside a leaf.'});
    yield const SseEvent('done', {
      'answer': 'Photosynthesis turns light into sugar inside a leaf.',
      'suggestions': ['How do I set up UPI?'],
      'active_agent': 'Documind-1B',
      'mode': 'general-ai',
      'citations': [],
    });
  }

  @override
  Future<Uint8List> getBytes(String url) async => Uint8List(0);

  @override
  Future<VoiceClip> speak(String text, {String voice = 'auto'}) async =>
      VoiceClip(spoken: text, voice: voice, locale: 'en-IN', fallback: true);
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('markdown keeps fenced code intact', () {
    final blocks = parseMarkdown('Hello\n\n```python\nprint(1)\n```\n\n- one');
    expect(blocks.map((b) => b.kind).toList(), ['p', 'code', 'ul']);
    expect(blocks[1].code, 'print(1)');
    expect(blocks[1].lang, 'python');
  });

  testWidgets('phone chat sends a message and toggles theme', (tester) async {
    final controller = AppController(store: MemoryStore(), client: FakeClient());
    addTearDown(controller.dispose);
    await tester.pumpWidget(DocumindApp(controller: controller));
    await tester.pump();
    await tester.pump();

    expect(find.text('What can I help with?'), findsOneWidget);
    await tester.tap(find.byKey(const Key('menu-button')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 800));
    expect(find.text('AI online'), findsOneWidget);
    await tester.tap(find.byKey(const Key('theme-toggle')));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 300));
    expect(controller.themeMode, ThemeMode.dark);
    await tester.tapAt(const Offset(700, 300));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));

    await tester.ensureVisible(find.text('Explain photosynthesis simply'));
    await tester.tap(find.text('Explain photosynthesis simply'));
    await tester.pump();
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 400));

    expect(find.textContaining('photosynthesis'), findsWidgets);
    expect(
      find.text('How do I set up UPI?'),
      findsOneWidget,
      reason: 'meta=${controller.activeChat?.turns.last.meta}',
    );

    final context = tester.element(find.textContaining('photosynthesis').first);
    expect(Theme.of(context).brightness, Brightness.dark);
  });

  testWidgets('cold start shows a retry banner', (tester) async {
    final controller = AppController(
      store: MemoryStore(),
      client: FakeClient(failHealth: true),
    );
    addTearDown(controller.dispose);
    await tester.pumpWidget(DocumindApp(controller: controller));
    await tester.pump();
    await tester.pump();
    expect(find.textContaining('waking up'), findsOneWidget);
    expect(find.text('Retry'), findsOneWidget);
  });

  testWidgets('image placeholder reaches 100 percent', (tester) async {
    var finished = false;
    await tester.pumpWidget(
      const MaterialApp(home: Scaffold(body: SizedBox.shrink())),
    );
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: ImageProgress(
            complete: false,
            onFinished: () => finished = true,
          ),
        ),
      ),
    );
    await tester.pump(const Duration(milliseconds: 240));
    expect(find.byKey(const Key('image-progress')), findsOneWidget);
    expect(find.text('Done · 100%'), findsNothing);

    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: ImageProgress(
            complete: true,
            serverPercent: 90,
            onFinished: () => finished = true,
          ),
        ),
      ),
    );
    await tester.pump();
    await tester.pump();
    expect(find.text('Done · 100%'), findsOneWidget);
    expect(finished, isTrue);
  });

  test('uploaded pdf is attached to the next answer', () async {
    final client = RecordingClient();
    final controller = AppController(
      store: MemoryStore(),
      client: client,
      autoHealth: false,
    );
    addTearDown(controller.dispose);
    final source = await controller.uploadBytes('notes.pdf', Uint8List.fromList(const [37, 80, 68, 70]));
    expect(source, 'notes.pdf');
    await controller.ask('What total is in the PDF?');
    expect(client.askSource, 'notes.pdf');
    expect(controller.activeChat!.turns.last.content, contains('4821'));
  });

  test('a photo that needs ocr is read and then indexed', () async {
    final client = RecordingClient(needsOcr: true);
    final controller = AppController(
      store: MemoryStore(),
      client: client,
      autoHealth: false,
    );
    addTearDown(controller.dispose);
    final source = await controller.uploadBytes('scan.png', Uint8List.fromList(const [1, 2, 3]));
    expect(source, 'scan.txt');
    expect(client.ocrText, 'INVOICE 4821');
    await controller.ask('What is the invoice total?');
    expect(client.askSource, 'scan.txt');
    expect(controller.activeChat!.turns.last.content, contains('4821'));
  });

  testWidgets('voice call screen shows listening controls', (tester) async {
    final controller = AppController(
      store: MemoryStore(),
      client: FakeClient(),
      autoHealth: false,
    );
    addTearDown(controller.dispose);
    await tester.pumpWidget(MaterialApp(
      theme: ThemeData(brightness: Brightness.dark),
      home: VoiceCallPage(controller: controller, autostart: false),
    ));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 80));
    expect(find.text('Listening'), findsOneWidget);
    expect(find.byTooltip('Mute'), findsOneWidget);
    expect(find.byTooltip('End call'), findsOneWidget);
    expect(find.byTooltip('Captions'), findsOneWidget);
    expect(find.textContaining('Auto'), findsWidgets);
  });
}

class RecordingClient implements DocumindClient {
  RecordingClient({this.needsOcr = false});

  final bool needsOcr;
  String? askSource;
  String? ocrText;

  @override
  String baseUrl = kDefaultApiBase;

  @override
  String? cookie;

  @override
  Future<Map<String, dynamic>> getJson(String path) async => {};

  @override
  Future<Map<String, dynamic>> deleteJson(String path) async => {'ok': true};

  @override
  Future<Uint8List> getBytes(String url) async => Uint8List(0);

  @override
  Future<VoiceClip> speak(String text, {String voice = 'auto'}) async =>
      VoiceClip(spoken: text, voice: voice, locale: 'en-IN', fallback: true);

  @override
  Future<Map<String, dynamic>> postJson(String path, Map<String, dynamic> body) async {
    if (path == '/api/ocr') {
      ocrText = 'INVOICE 4821';
      return {'text': ocrText, 'engine': 'local-bitmap'};
    }
    if (needsOcr && body['content_base64'] != null) {
      return {
        'ok': false,
        'needs_ocr': true,
        'message': 'No text could be read from this file.',
      };
    }
    final name = body['filename']?.toString() ?? 'notes.pdf';
    return {
      'ok': true,
      'message': 'Indexed $name',
      'document': {'source': name},
      'uploads': [
        {'source': name},
      ],
    };
  }

  @override
  Stream<SseEvent> postSse(String path, Map<String, dynamic> body) async* {
    askSource = body['source']?.toString();
    yield const SseEvent('meta', {'active_agent': 'Documind-1B', 'intent': 'document'});
    yield const SseEvent('done', {
      'answer': 'The invoice total is 4821.',
      'active_agent': 'Documind-1B',
      'mode': 'ai',
      'citations': [
        {'source': 'notes.pdf', 'title': 'notes.pdf'},
      ],
    });
  }
}
