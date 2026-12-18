import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:http/http.dart' as http;

import 'models.dart';
import 'sse.dart';

class ApiException implements Exception {
  ApiException(this.message, {this.status, this.waking = false, this.code});

  final String message;
  final int? status;
  final bool waking;
  final String? code;

  @override
  String toString() => message;
}

/// HTTP client for the Documind stdlib server.
///
/// Mutations send `X-DocuMind-Request: 1` (required once a session cookie
/// is present). Guests work without it; we send it anyway, matching the
/// web UI. Cookies are stored manually off the web, where the browser
/// keeps `documind_session` itself.
class VoiceClip {
  const VoiceClip({
    required this.spoken,
    required this.voice,
    required this.locale,
    required this.fallback,
    this.audio,
  });

  final String spoken;
  final String voice;
  final String locale;
  final bool fallback;
  final Uint8List? audio;
}

abstract class DocumindClient {
  String get baseUrl;
  set baseUrl(String value);
  String? cookie;

  Future<Map<String, dynamic>> getJson(String path);
  Future<Map<String, dynamic>> postJson(String path, Map<String, dynamic> body);
  Future<Map<String, dynamic>> deleteJson(String path);
  Stream<SseEvent> postSse(String path, Map<String, dynamic> body);
  Future<Uint8List> getBytes(String url);

  /// Neural speech, or a device-voice fallback when the service is busy.
  Future<VoiceClip> speak(String text, {String voice = 'auto'});
}

class HttpDocumindClient implements DocumindClient {
  HttpDocumindClient({http.Client? httpClient, String? baseUrl, this.cookie})
      : _http = httpClient ?? http.Client(),
        baseUrl = _normalise(baseUrl ?? kCompiledApiBase);

  final http.Client _http;

  @override
  String baseUrl;

  @override
  String? cookie;

  static String _normalise(String value) {
    var trimmed = value.trim();
    while (trimmed.endsWith('/')) {
      trimmed = trimmed.substring(0, trimmed.length - 1);
    }
    if (trimmed.isEmpty || trimmed == 'same-origin') {
      if (kIsWeb) return Uri.base.origin;
      return kDefaultApiBase;
    }
    return trimmed;
  }

  Uri _uri(String path) {
    if (path.startsWith('http://') || path.startsWith('https://')) {
      return Uri.parse(path);
    }
    final suffix = path.startsWith('/') ? path : '/$path';
    return Uri.parse('$baseUrl$suffix');
  }

  Map<String, String> _headers({bool write = false, String accept = 'application/json'}) {
    final headers = <String, String>{'Accept': accept};
    if (write) {
      headers['Content-Type'] = 'application/json; charset=utf-8';
      headers['X-DocuMind-Request'] = '1';
    }
    if (!kIsWeb && cookie != null && cookie!.isNotEmpty) {
      headers['Cookie'] = cookie!;
    }
    return headers;
  }

  void _captureCookie(Map<String, String> headers) {
    final raw = headers['set-cookie'];
    if (raw == null || raw.isEmpty) return;
    final match = RegExp(r'documind_session=([^;,]*)').firstMatch(raw);
    if (match == null) return;
    final value = match.group(1) ?? '';
    cookie = value.isEmpty ? null : 'documind_session=$value';
  }

  Map<String, dynamic> _decode(int status, String text, Map<String, String> headers) {
    _captureCookie(headers);
    Map<String, dynamic> body;
    try {
      final decoded = jsonDecode(text);
      body = decoded is Map ? Map<String, dynamic>.from(decoded) : {'value': decoded};
    } on FormatException {
      final waking = status == 502 || status == 503 || status == 504 || status == 0;
      throw ApiException(
        waking
            ? 'Documind is waking up. Free servers sleep when nobody is using them, and the first request can take about a minute.'
            : 'The server returned an unexpected response ($status).',
        status: status,
        waking: waking,
      );
    }
    if (status >= 400) {
      final waking = status == 502 || status == 503 || status == 504;
      var message = body['error']?.toString() ?? body['message']?.toString();
      if (status == 429) {
        message = 'Too many requests right now. Please wait a minute and try again.';
      }
      message ??= waking
          ? 'Documind is waking up. Please try again in a moment.'
          : 'Request failed ($status).';
      throw ApiException(message, status: status, waking: waking, code: body['code']?.toString());
    }
    return body;
  }

  Future<Map<String, dynamic>> _send(
    String method,
    String path, {
    Map<String, dynamic>? body,
    Duration timeout = const Duration(seconds: 90),
  }) async {
    try {
      final request = http.Request(method, _uri(path));
      request.headers.addAll(_headers(write: method != 'GET' && method != 'HEAD'));
      if (body != null) request.body = jsonEncode(body);
      final streamed = await _http.send(request).timeout(timeout);
      final text = await streamed.stream.bytesToString();
      return _decode(streamed.statusCode, text, streamed.headers);
    } on ApiException {
      rethrow;
    } on TimeoutException {
      throw ApiException(
        'Documind is taking a while to answer. Free servers sleep after idle time — wait a moment and try again.',
        waking: true,
      );
    } catch (error) {
      throw ApiException(
        'Can’t reach Documind right now. If this server was asleep, the first try wakes it — tap retry.',
        waking: true,
      );
    }
  }

  @override
  Future<Map<String, dynamic>> getJson(String path) => _send('GET', path);

  @override
  Future<Map<String, dynamic>> postJson(String path, Map<String, dynamic> body) =>
      _send('POST', path, body: body);

  @override
  Future<Map<String, dynamic>> deleteJson(String path) => _send('DELETE', path);

  @override
  Stream<SseEvent> postSse(String path, Map<String, dynamic> body) async* {
    final request = http.Request('POST', _uri(path));
    request.headers.addAll(_headers(write: true, accept: 'text/event-stream'));
    request.body = jsonEncode(body);
    final http.StreamedResponse streamed;
    try {
      streamed = await _http.send(request).timeout(const Duration(seconds: 90));
    } on TimeoutException {
      throw ApiException(
        'Documind is taking a while to answer. Free servers sleep after idle time — wait a moment and try again.',
        waking: true,
      );
    } catch (error) {
      if (error is ApiException) rethrow;
      throw ApiException(
        'Can’t reach Documind right now. If this server was asleep, the first try wakes it — tap retry.',
        waking: true,
      );
    }
    _captureCookie(streamed.headers);
    if (streamed.statusCode >= 400) {
      final text = await streamed.stream.bytesToString();
      _decode(streamed.statusCode, text, streamed.headers);
      return;
    }
    var buffer = '';
    await for (final chunk in streamed.stream.transform(utf8.decoder)) {
      final ready = <SseEvent>[];
      buffer = takeSse(buffer, chunk, ready.add);
      for (final event in ready) {
        yield event;
      }
    }
    if (buffer.trim().isNotEmpty) {
      final tail = parseSseBlock(buffer);
      if (tail != null) yield tail;
    }
  }

  @override
  Future<Uint8List> getBytes(String url) async {
    try {
      final response = await _http
          .get(_uri(url), headers: _headers())
          .timeout(const Duration(seconds: 90));
      _captureCookie(response.headers);
      if (response.statusCode >= 400) {
        throw ApiException('Could not download that file (${response.statusCode}).',
            status: response.statusCode);
      }
      return response.bodyBytes;
    } on ApiException {
      rethrow;
    } on TimeoutException {
      throw ApiException('The download timed out. Please try again.', waking: true);
    } catch (_) {
      throw ApiException('Could not download that file.');
    }
  }

  @override
  Future<VoiceClip> speak(String text, {String voice = 'auto'}) async {
    try {
      final request = http.Request('POST', _uri('/api/voice/neural'));
      request.headers.addAll(_headers(write: true, accept: 'audio/mpeg, application/json'));
      request.body = jsonEncode({'text': text, 'voice': voice});
      final streamed = await _http.send(request).timeout(const Duration(seconds: 30));
      _captureCookie(streamed.headers);
      final bytes = await streamed.stream.toBytes();
      final type = streamed.headers['content-type'] ?? '';
      if (type.startsWith('audio/') && bytes.isNotEmpty) {
        return VoiceClip(
          spoken: text,
          voice: streamed.headers['x-documind-voice'] ?? voice,
          locale: streamed.headers['x-documind-language'] ?? 'en',
          fallback: false,
          audio: bytes,
        );
      }
      Map<String, dynamic> body = {};
      try {
        final decoded = jsonDecode(utf8.decode(bytes));
        if (decoded is Map) body = Map<String, dynamic>.from(decoded);
      } on FormatException {
        body = {};
      }
      return VoiceClip(
        spoken: body['spoken']?.toString() ?? text,
        voice: body['voice']?.toString() ?? voice,
        locale: body['locale']?.toString() ?? 'en-IN',
        fallback: true,
      );
    } catch (_) {
      return VoiceClip(spoken: text, voice: voice, locale: 'en-IN', fallback: true);
    }
  }

  void close() => _http.close();
}
