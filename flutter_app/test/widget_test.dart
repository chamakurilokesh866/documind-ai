import 'dart:typed_data';

import 'package:documind/src/app.dart';
import 'package:documind/src/client.dart';
import 'package:documind/src/controller.dart';
import 'package:documind/src/markdown_view.dart';
import 'package:documind/src/models.dart';
import 'package:documind/src/sse.dart';
import 'package:documind/src/store.dart';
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
    expect(body['question'], 'What is UPI and how does it work?');
    expect(body['model'], 'auto');
    yield const SseEvent('meta', {'active_agent': 'Documind-1B', 'intent': 'conversation'});
    yield const SseEvent('delta', {'text': 'UPI moves money between bank accounts in real time.'});
    yield const SseEvent('done', {
      'answer': 'UPI moves money between bank accounts in real time.',
      'suggestions': ['How do I set up UPI?'],
      'active_agent': 'Documind-1B',
      'mode': 'general-ai',
      'citations': [],
    });
  }

  @override
  Future<Uint8List> getBytes(String url) async => Uint8List(0);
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
    await tester.pumpAndSettle();
    expect(find.text('AI online'), findsOneWidget);
    await tester.tap(find.byKey(const Key('theme-toggle')));
    await tester.pumpAndSettle();
    expect(controller.themeMode, ThemeMode.dark);
    Navigator.of(tester.element(find.byKey(const Key('menu-button')))).pop();
    await tester.pumpAndSettle();

    await tester.tap(find.text('What is UPI and how does it work?'));
    await tester.pump();
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 400));

    expect(find.textContaining('UPI moves money'), findsWidgets);
    expect(
      find.text('How do I set up UPI?'),
      findsOneWidget,
      reason: 'meta=${controller.activeChat?.turns.last.meta}',
    );

    final context = tester.element(find.textContaining('UPI moves money').first);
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
}
