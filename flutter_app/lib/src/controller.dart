import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:material_ui/material_ui.dart';

import 'client.dart';
import 'models.dart';
import 'sse.dart';
import 'store.dart';

enum LinkState { checking, online, waking, offline }

enum AppSection { chat, student, studio, tools, documents, settings }

class AppController extends ChangeNotifier {
  AppController({
    required this.store,
    DocumindClient? client,
    bool autoHealth = true,
  }) : client = client ?? HttpDocumindClient(baseUrl: _savedBase(store)) {
    _load();
    if (autoHealth) {
      unawaited(refreshHealth());
    }
  }

  final KvStore store;
  final DocumindClient client;

  static const _kBase = 'api_base';
  static const _kTheme = 'theme';
  static const _kLang = 'reply_lang';
  static const _kModel = 'model';
  static const _kSession = 'session_id';
  static const _kCookie = 'cookie';
  static const _kChats = 'chats';
  static const _kActive = 'active_chat';
  static const _kPrivacy = 'privacy';
  static const _kImages = 'images';
  static const _kLearn = 'learn';
  static const _kTopK = 'topk';
  static const _kProfile = 'student_profile';
  static const _kConsent = 'student_consent';

  ThemeMode themeMode = ThemeMode.system;
  String replyLanguage = 'auto';
  String model = 'auto';
  String sessionId = newSessionId();
  bool privacy = false;
  bool showImages = true;
  bool learnConsent = false;
  int topK = 5;
  List<LanguageOption> languages = LanguageOption.fallback;
  Map<String, dynamic>? health;
  LinkState link = LinkState.checking;
  String? linkError;
  List<ChatThread> chats = [];
  String? activeChatId;
  AppSection section = AppSection.chat;
  bool asking = false;
  String? toast;
  int toastGen = 0;
  Map<String, dynamic>? user;
  List<Map<String, dynamic>> uploads = [];
  Map<String, dynamic> studentProfile = {};
  bool studentConsent = false;
  String? pendingSource;
  List<String> pendingNames = [];

  StreamSubscription<SseEvent>? _sub;
  bool _cancelAsk = false;
  bool _disposed = false;
  int _healthGen = 0;
  bool _frameScheduled = false;
  bool _dirty = false;

  ChatThread? get activeChat {
    for (final chat in chats) {
      if (chat.id == activeChatId) return chat;
    }
    return null;
  }

  String get baseUrl => client.baseUrl;

  bool get aiConfigured {
    final features = asMap(health?['features']);
    return features['ai_configured'] == true;
  }

  static String _savedBase(KvStore store) {
    final saved = store.getString(_kBase);
    if (saved != null && saved.trim().isNotEmpty) return saved.trim();
    return kCompiledApiBase;
  }

  void _load() {
    final theme = store.getString(_kTheme);
    themeMode = switch (theme) {
      'light' => ThemeMode.light,
      'dark' => ThemeMode.dark,
      _ => ThemeMode.system,
    };
    replyLanguage = store.getString(_kLang) ?? 'auto';
    model = store.getString(_kModel) ?? 'auto';
    sessionId = store.getString(_kSession) ?? newSessionId();
    client.cookie = store.getString(_kCookie);
    privacy = store.getString(_kPrivacy) == '1';
    showImages = store.getString(_kImages) != '0';
    learnConsent = store.getString(_kLearn) == '1';
    topK = int.tryParse(store.getString(_kTopK) ?? '') ?? 5;
    chats = decodeChats(store.getString(_kChats));
    activeChatId = store.getString(_kActive);
    if (activeChat == null && chats.isNotEmpty) activeChatId = chats.first.id;
    studentConsent = store.getString(_kConsent) == '1';
    try {
      final raw = store.getString(_kProfile);
      if (raw != null) {
        final decoded = jsonDecode(raw);
        if (decoded is Map) studentProfile = Map<String, dynamic>.from(decoded);
      }
    } on FormatException {
      studentProfile = {};
    }
  }

  Future<void> _persistChats() async {
    if (chats.length > 40) {
      chats.sort((a, b) => b.updated.compareTo(a.updated));
      chats = chats.sublist(0, 40);
    }
    var encoded = encodeChats(chats);
    if (encoded.length > 900000) {
      for (final chat in chats.reversed) {
        for (final turn in chat.turns) {
          final meta = turn.meta;
          if (meta == null) continue;
          meta.remove('generated_images');
          meta.remove('images');
        }
      }
      encoded = encodeChats(chats);
    }
    await store.setString(_kChats, encoded);
    if (activeChatId != null) {
      await store.setString(_kActive, activeChatId!);
    }
  }

  void _emit() {
    if (!_disposed) notifyListeners();
  }

  void _schedule() {
    _dirty = true;
    if (_frameScheduled) return;
    _frameScheduled = true;
    try {
      WidgetsBinding.instance.scheduleFrameCallback((_) {
        _frameScheduled = false;
        if (_dirty) {
          _dirty = false;
          _emit();
        }
      });
    } catch (_) {
      _frameScheduled = false;
      _dirty = false;
      _emit();
    }
  }

  void showToast(String message) {
    toast = message;
    toastGen++;
    _emit();
  }

  Future<void> setTheme(ThemeMode mode) async {
    themeMode = mode;
    await store.setString(_kTheme, switch (mode) {
      ThemeMode.light => 'light',
      ThemeMode.dark => 'dark',
      ThemeMode.system => 'system',
    });
    _emit();
  }

  Future<void> setLanguage(String code) async {
    replyLanguage = code;
    await store.setString(_kLang, code);
    _emit();
    final match = languages.where((l) => l.code == code);
    final name = code == 'auto'
        ? 'Answers follow your question’s language'
        : 'Answers in ${match.isEmpty ? code : match.first.name}';
    showToast(name);
  }

  Future<void> setModel(String id) async {
    model = id;
    await store.setString(_kModel, id);
    _emit();
  }

  Future<void> setBaseUrl(String value) async {
    final next = value.trim().isEmpty ? kDefaultApiBase : value.trim();
    client.baseUrl = next.endsWith('/') ? next.substring(0, next.length - 1) : next;
    await store.setString(_kBase, client.baseUrl);
    _emit();
    await refreshHealth();
  }

  Future<void> updatePrefs({
    bool? privacyMode,
    bool? images,
    bool? learn,
    int? top,
  }) async {
    if (privacyMode != null) {
      privacy = privacyMode;
      await store.setString(_kPrivacy, privacy ? '1' : '0');
    }
    if (images != null) {
      showImages = images;
      await store.setString(_kImages, showImages ? '1' : '0');
    }
    if (learn != null) {
      learnConsent = learn;
      await store.setString(_kLearn, learnConsent ? '1' : '0');
    }
    if (top != null) {
      topK = top.clamp(1, 10);
      await store.setString(_kTopK, '$topK');
    }
    _emit();
  }

  Future<void> refreshHealth() async {
    final gen = ++_healthGen;
    link = LinkState.checking;
    _emit();
    try {
      final body = await client.getJson('/api/health');
      if (_disposed || gen != _healthGen) return;
      health = body;
      final features = asMap(body['features']);
      languages = LanguageOption.parse(features['language_options']);
      link = LinkState.online;
      linkError = null;
      if (client.cookie != null) {
        unawaited(_loadMe());
      }
    } on ApiException catch (error) {
      if (_disposed || gen != _healthGen) return;
      link = error.waking ? LinkState.waking : LinkState.offline;
      linkError = error.message;
    }
    _emit();
  }

  Future<void> _loadMe() async {
    try {
      final body = await client.getJson('/api/auth/me');
      user = body['user'] is Map ? Map<String, dynamic>.from(body['user'] as Map) : null;
      _emit();
    } on ApiException {
      user = null;
    }
  }

  void open(AppSection next) {
    section = next;
    _emit();
    if (next == AppSection.documents) unawaited(refreshUploads());
  }

  void newChat() {
    final chat = ChatThread(id: newId(), title: 'New chat', updated: DateTime.now());
    chats.insert(0, chat);
    activeChatId = chat.id;
    section = AppSection.chat;
    _emit();
    unawaited(_persistChats());
  }

  void openChat(String id) {
    activeChatId = id;
    section = AppSection.chat;
    _emit();
    unawaited(_persistChats());
  }

  Future<void> deleteChat(String id) async {
    chats.removeWhere((c) => c.id == id);
    if (activeChatId == id) activeChatId = chats.isEmpty ? null : chats.first.id;
    _emit();
    await _persistChats();
  }

  Future<void> renameChat(String id, String title) async {
    ChatThread? chat;
    for (final item in chats) {
      if (item.id == id) chat = item;
    }
    if (chat == null) return;
    final trimmed = title.trim();
    if (trimmed.isEmpty) return;
    chat.title = trimmed;
    chat.updated = DateTime.now();
    _emit();
    await _persistChats();
  }

  ChatThread _ensureChat(String question) {
    final existing = activeChat;
    if (existing != null) return existing;
    final chat = ChatThread(
      id: newId(),
      title: titleFromQuestion(question),
      updated: DateTime.now(),
    );
    chats.insert(0, chat);
    activeChatId = chat.id;
    return chat;
  }

  Future<void> ask(
    String question, {
    String? source,
    List<String> attachments = const [],
    bool regenerate = false,
    String? replyLang,
    bool spoken = false,
  }) async {
    var text = question.trim();
    final names = attachments.isNotEmpty ? attachments : List<String>.from(pendingNames);
    final usedSource = source ?? (names.length == 1 ? pendingSource : null);
    if (text.isEmpty && names.isNotEmpty) {
      text = switch (replyLanguage) {
        'hi' => 'इस दस्तावेज़ का सारांश दीजिए',
        'te' => 'ఈ పత్రాన్ని సంక్షిప్తంగా వివరించండి',
        'ta' => 'இந்த ஆவணத்தைச் சுருக்கமாகக் கூறுங்கள்',
        _ => 'Summarize this document',
      };
    }
    if (text.isEmpty || asking) return;
    pendingNames = [];
    pendingSource = null;
    final chat = _ensureChat(text);
    if (chat.title == 'New chat') chat.title = titleFromQuestion(text);
    final history = historyForApi(chat.turns);
    if (!regenerate) {
      chat.turns.add(ChatTurn(
        id: newId(),
        role: 'user',
        content: text,
        attachments: names,
      ));
    } else if (chat.turns.isNotEmpty && !chat.turns.last.isUser) {
      chat.turns.removeLast();
    }
    final pending = ChatTurn(
      id: newId(),
      role: 'assistant',
      content: '',
      question: text,
      streaming: true,
      imagePlaceholder: looksLikeImageAsk(text, model),
      status: 'Thinking…',
    );
    chat.turns.add(pending);
    chat.updated = DateTime.now();
    asking = true;
    _cancelAsk = false;
    section = AppSection.chat;
    _emit();

    final body = buildAskBody(
      question: spoken
          ? '$text\n\nReply out loud in two or three short sentences. No lists, headings, or markdown.'
          : text,
      sessionId: sessionId,
      model: model,
      replyLanguage: replyLang ?? replyLanguage,
      topK: topK,
      images: showImages,
      privacy: privacy,
      learnConsent: learnConsent,
      history: history,
      source: usedSource,
      regenerate: regenerate,
    );

    var streamed = '';
    Map<String, dynamic>? done;
    final completer = Completer<void>();

    void finish(Map<String, dynamic>? data, {required bool stopped}) {
      if (!pending.streaming) return;
      if (stopped) {
        pending.content = streamed.trim().isEmpty ? 'Stopped.' : streamed.trim();
        pending.meta = {'answer': pending.content, 'mode': 'stopped', 'citations': []};
      } else {
        final payload = data ??
            {
              'answer': streamed.trim().isEmpty
                  ? 'The answer stream ended early. Please try again.'
                  : streamed.trim(),
              'mode': streamed.trim().isEmpty ? 'error' : 'extractive',
            };
        pending.content = (payload['answer'] ?? streamed).toString();
        pending.meta = payload;
        final agent = payload['active_agent']?.toString();
        if (agent != null) pending.status = agent;
      }
      pending.streaming = false;
      pending.imagePlaceholder = pending.imagePlaceholder && _hasGenerated(pending.meta);
      asking = false;
      chat.updated = DateTime.now();
      if (chats.isNotEmpty && chats.first.id != chat.id) {
        chats.remove(chat);
        chats.insert(0, chat);
      }
      _emit();
      unawaited(_persistChats());
      unawaited(store.setString(_kSession, sessionId));
      if (!completer.isCompleted) completer.complete();
    }

    _sub = client.postSse('/api/ask/stream', body).listen(
      (event) {
        if (_cancelAsk) {
          finish(null, stopped: true);
          unawaited(_sub?.cancel());
          return;
        }
        if (event.event == 'progress') {
          pending.status = event.data['label']?.toString() ?? pending.status;
          final percent = event.data['percent'];
          if (percent is num) pending.serverPercent = percent.toDouble();
          _schedule();
        } else if (event.event == 'meta') {
          pending.meta = {...?pending.meta, ...event.data};
          final intent = event.data['intent']?.toString();
          if (intent == 'image_generate') {
            pending.imagePlaceholder = true;
          } else if (intent != null) {
            pending.imagePlaceholder = false;
          }
          final agent = event.data['active_agent']?.toString();
          if (agent != null) pending.status = '$agent is answering…';
          _schedule();
        } else if (event.event == 'delta') {
          streamed += event.data['text']?.toString() ?? '';
          if (!pending.imagePlaceholder) pending.content = streamed;
          _schedule();
        } else if (event.event == 'done') {
          done = event.data;
          finish(done, stopped: false);
        } else if (event.event == 'error') {
          finish({
            'answer': event.data['error']?.toString() ?? 'Something went wrong.',
            'mode': 'error',
            'abstained': true,
          }, stopped: false);
        }
      },
      onError: (Object error, StackTrace stack) async {
        if (!pending.streaming) return;
        final message = error is ApiException
            ? error.message
            : 'Couldn’t reach the Documind server. Check your connection and try again.';
        final fallback = await _fallbackAsk(body, streamed, message);
        finish(fallback, stopped: false);
      },
      onDone: () {
        if (_cancelAsk) {
          finish(null, stopped: true);
        } else if (pending.streaming) {
          finish(done, stopped: false);
        }
      },
      cancelOnError: true,
    );
    await completer.future;
  }

  bool _hasGenerated(Map<String, dynamic>? meta) {
    final images = meta?['generated_images'];
    return images is List && images.isNotEmpty;
  }

  Future<Map<String, dynamic>> _fallbackAsk(
    Map<String, dynamic> body,
    String streamed,
    String fallbackMessage,
  ) async {
    if (streamed.trim().isNotEmpty) {
      return {'answer': streamed.trim(), 'mode': 'extractive', 'citations': []};
    }
    try {
      return await client.postJson('/api/ask', body);
    } on ApiException catch (error) {
      return {'answer': error.message, 'mode': 'error', 'abstained': true};
    } catch (_) {
      return {'answer': fallbackMessage, 'mode': 'error', 'abstained': true};
    }
  }

  void stop() {
    _cancelAsk = true;
    unawaited(_sub?.cancel());
  }

  Future<void> feedback(ChatTurn turn, String rating) async {
    final question = turn.question ?? '';
    final answer = turn.content;
    if (question.isEmpty || answer.isEmpty) return;
    try {
      await client.postJson('/api/feedback', {
        'rating': rating,
        'question': question,
        'answer': answer,
        'consent': learnConsent && !privacy,
        'privacy_mode': privacy,
        'language': replyLanguage,
        'mode': turn.meta?['mode']?.toString() ?? '',
        'agent': turn.meta?['active_agent']?.toString() ?? '',
        'session_id': sessionId,
      });
      showToast(rating == 'up' ? 'Thanks — marked helpful' : 'Thanks — marked not helpful');
    } on ApiException catch (error) {
      showToast(error.message);
    }
  }

  Future<Map<String, dynamic>?> exportAnswer(ChatTurn turn, String format) async {
    try {
      final body = await client.postJson('/api/export', {
        'format': format,
        'question': turn.question ?? '',
        'answer': turn.content,
        'agent': turn.meta?['active_agent'] ?? '',
        'trust_panel': turn.meta?['trust_panel'],
        'citations': turn.meta?['citations'] ?? [],
      });
      return asMap(body['export']);
    } on ApiException catch (error) {
      showToast(error.message);
      return null;
    }
  }

  Future<void> refreshUploads() async {
    try {
      final body = await client.getJson('/api/sources?session_id=$sessionId');
      uploads = mapList(body['uploads']);
      _emit();
    } on ApiException catch (error) {
      showToast(error.message);
    }
  }

  Future<void> pickAndUpload() async {
    List<PlatformFile> files;
    try {
      files = await FilePicker.pickFiles(
        dialogTitle: 'Add a document',
        type: FileType.custom,
        allowedExtensions: const [
          'pdf', 'txt', 'md', 'csv', 'json', 'jsonl', 'docx',
          'png', 'jpg', 'jpeg', 'webp', 'gif',
        ],
      );
    } catch (error) {
      showToast('Could not open the file picker.');
      return;
    }
    if (files.isEmpty) return;
    for (final file in files) {
      Uint8List bytes;
      try {
        bytes = await file.readAsBytes();
      } catch (_) {
        showToast('Could not read ${file.name}.');
        continue;
      }
      await uploadBytes(file.name, bytes);
    }
  }

  /// Index a PDF, text file, or image. Returns the server source name
  /// when the text was stored for the next question.
  Future<String?> uploadBytes(String filename, Uint8List bytes) async {
    if (bytes.length > 10 * 1024 * 1024) {
      showToast('$filename is larger than 10 MB.');
      return null;
    }
    showToast('Uploading $filename…');
    try {
      final body = await client.postJson('/api/upload', {
        'session_id': sessionId,
        'filename': filename,
        'content_base64': base64Encode(bytes),
      });
      if (body['needs_ocr'] == true) {
        final name = filename.toLowerCase();
        final image = name.endsWith('.png') ||
            name.endsWith('.jpg') ||
            name.endsWith('.jpeg') ||
            name.endsWith('.webp') ||
            name.endsWith('.gif');
        if (image) return await _ocrThenUpload(filename, bytes);
        showToast(body['message']?.toString() ??
            'No text could be read from $filename. Paste the text, or upload a text-based PDF.');
        return null;
      }
      if (body['ok'] == false) {
        showToast(body['message']?.toString() ?? 'Upload failed.');
        return null;
      }
      return _rememberUpload(filename, body);
    } on ApiException catch (error) {
      showToast(error.message);
      return null;
    }
  }

  String? _rememberUpload(String filename, Map<String, dynamic> body) {
    uploads = mapList(body['uploads']);
    final source = asMap(body['document'])['source']?.toString();
    if (source != null) {
      pendingNames = [...pendingNames, filename];
      pendingSource = pendingNames.length == 1 ? source : null;
    }
    showToast(body['message']?.toString() ?? 'Uploaded $filename');
    return source;
  }

  Future<String?> _ocrThenUpload(String filename, Uint8List bytes) async {
    try {
      final ocr = await client.postJson('/api/ocr', {
        'image_base64': base64Encode(bytes),
        'language': replyLanguage == 'auto' ? 'en' : replyLanguage,
      });
      final text = ocr['text']?.toString() ?? '';
      if (text.trim().isEmpty) {
        showToast(ocr['error']?.toString() ??
            'No text could be read from that image. Retake it in even light, or paste the text.');
        return null;
      }
      final stem = filename.replaceAll(RegExp(r'\.[A-Za-z0-9]{1,5}$'), '');
      final body = await client.postJson('/api/upload', {
        'session_id': sessionId,
        'filename': '${stem.isEmpty ? 'scan' : stem}.txt',
        'text': text,
      });
      return _rememberUpload(filename, body);
    } on ApiException catch (error) {
      showToast(error.message);
      return null;
    }
  }

  Future<void> uploadPastedText(String filename, String text) async {
    final name = filename.trim().isEmpty ? 'notes.txt' : filename.trim();
    try {
      final body = await client.postJson('/api/upload', {
        'session_id': sessionId,
        'filename': name.contains('.') ? name : '$name.txt',
        'text': text,
      });
      uploads = mapList(body['uploads']);
      showToast(body['message']?.toString() ?? 'Indexed $name');
    } on ApiException catch (error) {
      showToast(error.message);
    }
  }

  Future<void> addLink(String url) async {
    try {
      final body = await client.postJson('/api/link', {
        'url': url.trim(),
        'session_id': sessionId,
      });
      await refreshUploads();
      showToast(body['message']?.toString() ?? 'Page added');
    } on ApiException catch (error) {
      showToast(error.message);
    }
  }

  Future<void> clearSession() async {
    try {
      await client.deleteJson('/api/session?session_id=$sessionId');
      uploads = [];
      showToast('Cleared documents for this session');
      _emit();
    } on ApiException catch (error) {
      showToast(error.message);
    }
  }

  Future<Map<String, dynamic>> post(String path, Map<String, dynamic> body) {
    return client.postJson(path, body);
  }

  Future<Map<String, dynamic>> get(String path) => client.getJson(path);

  Future<Uint8List> download(String url) => client.getBytes(url);

  Future<void> saveStudentProfile(Map<String, dynamic> profile, {required bool consent}) async {
    studentConsent = consent;
    studentProfile = profile;
    await store.setString(_kConsent, consent ? '1' : '0');
    await store.setString(_kProfile, jsonEncode(profile));
    _emit();
  }

  Future<void> clearStudentProfile() async {
    studentConsent = false;
    studentProfile = {};
    await store.remove(_kProfile);
    await store.setString(_kConsent, '0');
    _emit();
  }

  Map<String, dynamic> get profileForRequest => studentConsent ? studentProfile : {};

  Future<bool> signIn({required bool signup, required String email, required String password, String? name}) async {
    try {
      final payload = {'email': email.trim(), 'password': password};
      if (signup && name != null && name.trim().isNotEmpty) {
        payload['name'] = name.trim();
      }
      final body = await client.postJson(signup ? '/api/auth/signup' : '/api/auth/login', payload);
      if (client.cookie != null) await store.setString(_kCookie, client.cookie!);
      user = body['user'] is Map ? Map<String, dynamic>.from(body['user'] as Map) : null;
      showToast(signup ? 'Account created' : 'Signed in');
      _emit();
      return true;
    } on ApiException catch (error) {
      showToast(error.message);
      return false;
    }
  }

  Future<void> signOut() async {
    try {
      await client.postJson('/api/auth/logout', {});
    } on ApiException {
      // Cookie is cleared locally either way.
    }
    client.cookie = null;
    user = null;
    await store.remove(_kCookie);
    showToast('Signed out');
  }

  Future<List<Map<String, dynamic>>> memories() async {
    final body = await client.getJson('/api/memory');
    return mapList(body['memories'] ?? body['items']);
  }

  Future<void> addMemory(String text) async {
    await client.postJson('/api/memory', {'content': text, 'text': text});
  }

  Future<void> deleteMemory(String id) async {
    await client.deleteJson('/api/memory/$id');
  }

  @override
  void dispose() {
    _disposed = true;
    unawaited(_sub?.cancel());
    final httpClient = client;
    if (httpClient is HttpDocumindClient) httpClient.close();
    super.dispose();
  }
}
