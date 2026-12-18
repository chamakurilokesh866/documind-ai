import 'dart:convert';
import 'dart:math';

/// Live deployment. Override at build time with
/// `--dart-define=DOCUMIND_API_BASE=https://example.com`.
const String kDefaultApiBase = 'https://documind-ai-h4cm.onrender.com';

const String kCompiledApiBase = String.fromEnvironment(
  'DOCUMIND_API_BASE',
  defaultValue: kDefaultApiBase,
);

const int kMaxHistoryTurns = 12;
const int kMaxHistoryChars = 2000;

class AgentMode {
  const AgentMode(this.id, this.label, this.blurb);
  final String id;
  final String label;
  final String blurb;
}

const List<AgentMode> kAgents = [
  AgentMode('auto', 'Auto', 'Picks the right model for the message'),
  AgentMode('documind-1b', 'Documind-1B', 'Chat, documents and everyday questions'),
  AgentMode('codemind-1b', 'CodeMind-1B', 'Coding only'),
  AgentMode('visionmind-1b', 'VisionMind-1B', 'Image generation'),
  AgentMode('researchmind-1b', 'ResearchMind-1B', 'Sourced research reports'),
  AgentMode('deepseek', 'DeepSeek', 'Third-party reasoning model'),
];

class LanguageOption {
  const LanguageOption({required this.code, required this.name, required this.native});
  final String code;
  final String name;
  final String native;

  String get label => code == 'en' ? 'English' : '$native · $name';

  static const fallback = <LanguageOption>[
    LanguageOption(code: 'en', name: 'English', native: 'English'),
    LanguageOption(code: 'hi', name: 'Hindi', native: 'हिन्दी'),
    LanguageOption(code: 'te', name: 'Telugu', native: 'తెలుగు'),
    LanguageOption(code: 'ta', name: 'Tamil', native: 'தமிழ்'),
    LanguageOption(code: 'kn', name: 'Kannada', native: 'ಕನ್ನಡ'),
    LanguageOption(code: 'ml', name: 'Malayalam', native: 'മലയാളം'),
    LanguageOption(code: 'mr', name: 'Marathi', native: 'मराठी'),
    LanguageOption(code: 'bn', name: 'Bengali', native: 'বাংলা'),
    LanguageOption(code: 'gu', name: 'Gujarati', native: 'ગુજરાતી'),
    LanguageOption(code: 'pa', name: 'Punjabi', native: 'ਪੰਜਾਬੀ'),
    LanguageOption(code: 'or', name: 'Odia', native: 'ଓଡ଼ିଆ'),
    LanguageOption(code: 'as', name: 'Assamese', native: 'অসমীয়া'),
    LanguageOption(code: 'ur', name: 'Urdu', native: 'اردو'),
    LanguageOption(code: 'sa', name: 'Sanskrit', native: 'संस्कृतम्'),
    LanguageOption(code: 'de', name: 'German', native: 'Deutsch'),
  ];

  static List<LanguageOption> parse(dynamic raw) {
    if (raw is! List) return fallback;
    final out = <LanguageOption>[];
    for (final item in raw) {
      if (item is! Map) continue;
      final code = item['code']?.toString() ?? '';
      if (code.isEmpty) continue;
      out.add(LanguageOption(
        code: code,
        name: item['name']?.toString() ?? code,
        native: item['native']?.toString() ?? item['name']?.toString() ?? code,
      ));
    }
    return out.isEmpty ? fallback : out;
  }
}

class ChatTurn {
  ChatTurn({
    required this.id,
    required this.role,
    required this.content,
    this.question,
    this.meta,
    this.streaming = false,
    this.imagePlaceholder = false,
    this.status,
    this.serverPercent,
    this.attachments = const [],
  });

  final String id;
  final String role;
  String content;
  String? question;
  Map<String, dynamic>? meta;
  bool streaming;
  bool imagePlaceholder;
  String? status;
  double? serverPercent;
  List<String> attachments;

  bool get isUser => role == 'user';

  Map<String, dynamic> toJson() => {
        'id': id,
        'role': role,
        'content': content,
        'question': question,
        'meta': _slimMeta(meta),
        'attachments': attachments,
      };

  static ChatTurn fromJson(Map<String, dynamic> json) {
    final attachments = json['attachments'];
    return ChatTurn(
      id: json['id']?.toString() ?? newId(),
      role: json['role']?.toString() ?? 'assistant',
      content: json['content']?.toString() ?? '',
      question: json['question']?.toString(),
      meta: json['meta'] is Map ? Map<String, dynamic>.from(json['meta'] as Map) : null,
      attachments: attachments is List
          ? attachments.map((e) => e.toString()).toList()
          : const [],
    );
  }
}

class ChatThread {
  ChatThread({
    required this.id,
    required this.title,
    required this.updated,
    List<ChatTurn>? turns,
  }) : turns = turns ?? [];

  final String id;
  String title;
  DateTime updated;
  final List<ChatTurn> turns;

  Map<String, dynamic> toJson() => {
        'id': id,
        'title': title,
        'updated': updated.toIso8601String(),
        'turns': turns.map((t) => t.toJson()).toList(),
      };

  static ChatThread fromJson(Map<String, dynamic> json) {
    final rawTurns = json['turns'];
    return ChatThread(
      id: json['id']?.toString() ?? newId(),
      title: json['title']?.toString() ?? 'New chat',
      updated: DateTime.tryParse(json['updated']?.toString() ?? '') ?? DateTime.now(),
      turns: rawTurns is List
          ? rawTurns
              .whereType<Map>()
              .map((e) => ChatTurn.fromJson(Map<String, dynamic>.from(e)))
              .toList()
          : [],
    );
  }
}

Map<String, dynamic>? _slimMeta(Map<String, dynamic>? meta) {
  if (meta == null) return null;
  final copy = Map<String, dynamic>.from(meta);
  copy.remove('chunks');
  copy.remove('answer_full');
  for (final key in ['generated_images', 'images']) {
    final list = copy[key];
    if (list is! List) continue;
    copy[key] = list.map((item) {
      if (item is! Map) return item;
      final map = Map<String, dynamic>.from(item);
      final url = map['url']?.toString() ?? '';
      if (url.startsWith('data:') && url.length > 48000) {
        map.remove('url');
        map['omitted'] = true;
      }
      return map;
    }).toList();
  }
  return copy;
}

final _idRandom = Random();

String newId() {
  const alphabet = 'abcdefghijklmnopqrstuvwxyz0123456789';
  return List.generate(12, (_) => alphabet[_idRandom.nextInt(alphabet.length)]).join();
}

String newSessionId() {
  const alphabet = 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';
  return List.generate(18, (_) => alphabet[_idRandom.nextInt(alphabet.length)]).join();
}

/// Body for `POST /api/ask` and `POST /api/ask/stream`.
Map<String, dynamic> buildAskBody({
  required String question,
  required String sessionId,
  required String model,
  required String replyLanguage,
  required int topK,
  required bool images,
  required bool privacy,
  required bool learnConsent,
  required List<Map<String, String>> history,
  String? source,
  bool regenerate = false,
}) {
  final body = <String, dynamic>{
    'question': question,
    'model': model,
    'top_k': topK.clamp(1, 10),
    'session_id': sessionId,
    'history': history,
    'images': images,
    'reply_language': replyLanguage,
    'privacy_mode': privacy,
    'learn_consent': learnConsent && !privacy,
  };
  if (source != null && source.isNotEmpty) body['source'] = source;
  if (regenerate) body['regenerate'] = true;
  return body;
}

List<Map<String, String>> historyForApi(List<ChatTurn> turns) {
  final usable = turns.where((t) => !t.streaming && t.content.trim().isNotEmpty);
  final sliced = usable.length > kMaxHistoryTurns
      ? usable.toList().sublist(usable.length - kMaxHistoryTurns)
      : usable.toList();
  return [
    for (final turn in sliced)
      {
        'role': turn.role == 'user' ? 'user' : 'assistant',
        'content': turn.content.length > kMaxHistoryChars
            ? turn.content.substring(0, kMaxHistoryChars)
            : turn.content,
      },
  ];
}

final RegExp kImageAskPattern = RegExp(
  r'\b(generate|create|draw|make|paint|design|render)\b[^.?!]{0,40}\b(image|picture|photo|drawing|painting|poster|logo|illustration|wallpaper)\b',
  caseSensitive: false,
);

bool looksLikeImageAsk(String question, String model) {
  if (model == 'visionmind-1b') {
    final directive = RegExp(
      r'^(in|answer in|reply in)\s+\S+$',
      caseSensitive: false,
    );
    if (!directive.hasMatch(question.trim())) return true;
  }
  return kImageAskPattern.hasMatch(question);
}

String titleFromQuestion(String question) {
  final compact = question.replaceAll(RegExp(r'\s+'), ' ').trim();
  if (compact.length <= 48) return compact;
  return '${compact.substring(0, 48).trim()}…';
}

String encodeChats(List<ChatThread> chats) =>
    jsonEncode(chats.map((c) => c.toJson()).toList());

List<ChatThread> decodeChats(String? raw) {
  if (raw == null || raw.isEmpty) return [];
  try {
    final decoded = jsonDecode(raw);
    if (decoded is! List) return [];
    return decoded
        .whereType<Map>()
        .map((e) => ChatThread.fromJson(Map<String, dynamic>.from(e)))
        .toList();
  } on FormatException {
    return [];
  }
}

Map<String, dynamic> asMap(dynamic value) =>
    value is Map ? Map<String, dynamic>.from(value) : <String, dynamic>{};

List<String> stringList(dynamic value, {int limit = 8}) {
  if (value is! List) return const [];
  return value
      .map((e) => e.toString().trim())
      .where((s) => s.isNotEmpty)
      .take(limit)
      .toList();
}

List<Map<String, dynamic>> mapList(dynamic value) {
  if (value is! List) return const [];
  return value.whereType<Map>().map((e) => Map<String, dynamic>.from(e)).toList();
}
