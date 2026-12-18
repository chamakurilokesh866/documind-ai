/// Server-sent events from `POST /api/ask/stream`.
///
/// The Python server writes blocks of:
///
/// ```
/// event: <name>
/// data: <json>
///
/// ```
library;

import 'dart:convert';

class SseEvent {
  const SseEvent(this.event, this.data);

  final String event;
  final Map<String, dynamic> data;
}

/// Consumes a chunk of an SSE byte-stream (already decoded to text) and
/// returns the unparsed tail. [emit] is called for every complete block.
String takeSse(String buffer, String chunk, void Function(SseEvent event) emit) {
  buffer += chunk.replaceAll('\r\n', '\n').replaceAll('\r', '\n');
  while (true) {
    final split = buffer.indexOf('\n\n');
    if (split < 0) break;
    final block = buffer.substring(0, split);
    buffer = buffer.substring(split + 2);
    final event = parseSseBlock(block);
    if (event != null) emit(event);
  }
  return buffer;
}

SseEvent? parseSseBlock(String block) {
  var name = 'message';
  final dataLines = <String>[];
  for (final raw in block.split('\n')) {
    final line = raw.trimRight();
    if (line.isEmpty || line.startsWith(':')) continue;
    if (line.startsWith('event:')) {
      name = line.substring(6).trim();
    } else if (line.startsWith('data:')) {
      var value = line.substring(5);
      if (value.startsWith(' ')) value = value.substring(1);
      dataLines.add(value);
    }
  }
  if (dataLines.isEmpty) return null;
  final payload = dataLines.join('\n');
  try {
    final decoded = jsonDecode(payload);
    if (decoded is Map) {
      return SseEvent(name, Map<String, dynamic>.from(decoded));
    }
    return SseEvent(name, {'value': decoded});
  } on FormatException {
    return null;
  }
}
