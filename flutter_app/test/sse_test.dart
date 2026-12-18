import 'package:documind/src/controller.dart';
import 'package:documind/src/models.dart';
import 'package:documind/src/sse.dart';
import 'package:documind/src/store.dart';
import 'package:flutter_test/flutter_test.dart';

import 'widget_test.dart';

void main() {
  test('parses SSE blocks split across chunks', () {
    final events = <SseEvent>[];
    var buffer = takeSse('', 'event: meta\ndata: {"intent":"conversa', events.add);
    expect(events, isEmpty);
    buffer = takeSse(buffer, 'tion"}\n\nevent: delta\ndata: {"text":"Hello"}\n\n', events.add);
    expect(buffer, isEmpty);
    expect(events.map((e) => e.event).toList(), ['meta', 'delta']);
    expect(events[0].data['intent'], 'conversation');
    expect(events[1].data['text'], 'Hello');
  });

  test('ignores comments and accepts CRLF', () {
    final events = <SseEvent>[];
    takeSse('', ': ping\r\nevent: done\r\ndata: {"answer":"ok"}\r\n\r\n', events.add);
    expect(events.single.event, 'done');
    expect(events.single.data['answer'], 'ok');
  });

  test('ask body matches the server contract', () {
    final body = buildAskBody(
      question: 'What is UPI?',
      sessionId: 'session1234',
      model: 'auto',
      replyLanguage: 'hi',
      topK: 5,
      images: true,
      privacy: false,
      learnConsent: true,
      history: const [
        {'role': 'user', 'content': 'hi'},
      ],
      source: 'notes.txt',
    );
    expect(body['question'], 'What is UPI?');
    expect(body['model'], 'auto');
    expect(body['reply_language'], 'hi');
    expect(body['session_id'], 'session1234');
    expect(body['top_k'], 5);
    expect(body['images'], isTrue);
    expect(body['privacy_mode'], isFalse);
    expect(body['learn_consent'], isTrue);
    expect(body['source'], 'notes.txt');
    expect(body['history'], hasLength(1));
  });

  test('privacy mode turns learning off', () {
    final body = buildAskBody(
      question: 'Hi',
      sessionId: 'session1234',
      model: 'auto',
      replyLanguage: 'auto',
      topK: 99,
      images: false,
      privacy: true,
      learnConsent: true,
      history: const [],
    );
    expect(body['top_k'], 10);
    expect(body['learn_consent'], isFalse);
    expect(body['privacy_mode'], isTrue);
  });

  test('ask applies the done event', () async {
    final controller = AppController(
      store: MemoryStore(),
      client: FakeClient(),
      autoHealth: false,
    );
    addTearDown(controller.dispose);
    await controller.ask('What is UPI and how does it work?');
    final meta = controller.activeChat!.turns.last.meta;
    expect(controller.asking, isFalse);
    expect(meta?['suggestions'], ['How do I set up UPI?']);
  });

  test('history keeps the last 12 turns', () {
    final turns = [
      for (var i = 0; i < 20; i++)
        ChatTurn(id: '$i', role: i.isEven ? 'user' : 'assistant', content: 'turn $i'),
    ];
    final history = historyForApi(turns);
    expect(history, hasLength(12));
    expect(history.first['content'], 'turn 8');
    expect(history.last['content'], 'turn 19');
  });
}
