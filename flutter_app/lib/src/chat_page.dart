import 'dart:async';
import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:share_plus/share_plus.dart';
import 'package:speech_to_text/speech_to_text.dart';

import 'controller.dart';
import 'particles.dart';
import 'voice_call_page.dart';
import 'markdown_view.dart';
import 'models.dart';
import 'theme.dart';
import 'widgets.dart';

class _Starter {
  const _Starter(this.text, this.hint, {this.agent, this.upload = false});
  final String text;
  final String hint;
  final String? agent;
  final bool upload;
}

const _starters = [
  _Starter('Explain photosynthesis simply', 'Education'),
  _Starter('Write a Python function', 'Coding', agent: 'codemind-1b'),
  _Starter('Draft a one-page business plan', 'Business'),
  _Starter('Summarise my uploaded PDF', 'Documents', upload: true),
  _Starter('What is Ayushman Bharat?', 'Healthcare'),
];

class ChatPage extends StatefulWidget {
  const ChatPage({super.key, required this.controller});
  final AppController controller;

  @override
  State<ChatPage> createState() => _ChatPageState();
}

class _ChatPageState extends State<ChatPage> {
  final _input = TextEditingController();
  final _focus = FocusNode();
  final _scroll = ScrollController();

  AppController get c => widget.controller;

  @override
  void initState() {
    super.initState();
    c.addListener(_stickToBottom);
    _focus.onKeyEvent = (node, event) {
      if (event is KeyDownEvent &&
          event.logicalKey == LogicalKeyboardKey.enter &&
          !HardwareKeyboard.instance.isShiftPressed) {
        _send();
        return KeyEventResult.handled;
      }
      return KeyEventResult.ignored;
    };
  }

  @override
  void dispose() {
    c.removeListener(_stickToBottom);
    _input.dispose();
    _focus.dispose();
    _scroll.dispose();
    super.dispose();
  }

  void _stickToBottom() {
    if (!mounted || !c.asking || !_scroll.hasClients) return;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!_scroll.hasClients) return;
      if (_scroll.offset > 2) _scroll.jumpTo(0);
    });
  }

  void _send() {
    final text = _input.text;
    if (text.trim().isEmpty && c.pendingNames.isEmpty) return;
    _input.clear();
    c.ask(text);
  }

  @override
  Widget build(BuildContext context) {
    final chat = c.activeChat;
    final turns = chat?.turns ?? const <ChatTurn>[];
    final wide = MediaQuery.sizeOf(context).width >= 900;
    return Column(
      children: [
        if (wide) _DesktopBar(controller: c),
        Expanded(
          child: turns.isEmpty
              ? Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 768),
                    child: _Welcome(controller: c),
                  ),
                )
              : Center(
                  child: ConstrainedBox(
                    constraints: const BoxConstraints(maxWidth: 768),
                    child: ListView.builder(
                  controller: _scroll,
                  reverse: true,
                  padding: const EdgeInsets.fromLTRB(16, 12, 16, 12),
                  scrollCacheExtent: const ScrollCacheExtent.pixels(900),
                  itemCount: turns.length,
                  itemBuilder: (context, index) {
                    final turn = turns[turns.length - 1 - index];
                    return RepaintBoundary(
                      child: Appear(
                        key: ValueKey(turn.id),
                        child: _TurnView(controller: c, turn: turn),
                      ),
                    );
                  },
                    ),
                  ),
                ),
        ),
        _Composer(
          controller: c,
          input: _input,
          focus: _focus,
          onSend: _send,
        ),
      ],
    );
  }
}

class _DesktopBar extends StatelessWidget {
  const _DesktopBar({required this.controller});
  final AppController controller;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(8, 6, 8, 0),
      child: Row(
        children: [
          ModelMenu(controller: controller),
          const Spacer(),
          IconButton(
            tooltip: 'New chat',
            onPressed: controller.newChat,
            icon: const Icon(Icons.edit_outlined),
          ),
        ],
      ),
    );
  }
}

class _Welcome extends StatelessWidget {
  const _Welcome({required this.controller});
  final AppController controller;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return LayoutBuilder(
      builder: (context, constraints) {
        return SingleChildScrollView(
          padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 12),
          child: ConstrainedBox(
            constraints: BoxConstraints(minHeight: constraints.maxHeight - 24),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
        const DocumindMark(),
        const SizedBox(height: 8),
        Text(
          'What can I help with?',
          textAlign: TextAlign.center,
          style: theme.textTheme.headlineMedium,
        ),
        const SizedBox(height: 22),
        Wrap(
          alignment: WrapAlignment.center,
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final starter in _starters)
              OutlinedButton(
                style: OutlinedButton.styleFrom(
                  shape: const StadiumBorder(),
                  padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                  side: BorderSide(color: theme.colorScheme.outlineVariant),
                ),
                onPressed: () {
                  if (starter.upload) {
                    if (controller.uploads.isEmpty) {
                      controller.open(AppSection.documents);
                      controller.showToast('Upload a document first, then I’ll summarise it');
                      return;
                    }
                    final source = controller.uploads.first['source']?.toString();
                    controller.ask(
                      'Summarise the uploaded document: key points, important details and conclusions.',
                      source: source ?? '__uploads__',
                    );
                    return;
                  }
                  if (starter.agent != null) controller.setModel(starter.agent!);
                  controller.ask(starter.text);
                },
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 280),
                  child: Text(starter.text, textAlign: TextAlign.center),
                ),
              ),
          ],
        ),
              ],
            ),
          ),
        );
      },
    );
  }
}

class _Composer extends StatefulWidget {
  const _Composer({
    required this.controller,
    required this.input,
    required this.focus,
    required this.onSend,
  });

  final AppController controller;
  final TextEditingController input;
  final FocusNode focus;
  final VoidCallback onSend;

  @override
  State<_Composer> createState() => _ComposerState();
}

class _ComposerState extends State<_Composer> {
  final _speech = SpeechToText();
  bool _dictating = false;

  AppController get controller => widget.controller;
  TextEditingController get input => widget.input;
  FocusNode get focus => widget.focus;
  VoidCallback get onSend => widget.onSend;

  @override
  void dispose() {
    unawaited(_speech.stop().catchError((_) => false));
    super.dispose();
  }

  Future<void> _dictate() async {
    if (_dictating) {
      await _speech.stop();
      if (mounted) setState(() => _dictating = false);
      return;
    }
    var ready = false;
    try {
      ready = await _speech.initialize();
    } catch (_) {
      ready = false;
    }
    if (!ready || !mounted) return;
    setState(() => _dictating = true);
    await _speech.listen(
      onResult: (result) {
        input.text = result.recognizedWords;
        input.selection = TextSelection.collapsed(offset: input.text.length);
        if (result.finalResult && mounted) setState(() => _dictating = false);
      },
      listenOptions: SpeechListenOptions(
        partialResults: true,
        listenFor: const Duration(seconds: 20),
        pauseFor: const Duration(seconds: 2),
      ),
    );
  }

  void _openCall() {
    Navigator.of(context).push(PageRouteBuilder<void>(
      transitionDuration: const Duration(milliseconds: 280),
      pageBuilder: (context, animation, secondary) => FadeTransition(
        opacity: animation,
        child: VoiceCallPage(controller: controller),
      ),
    ));
  }

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    final border = Theme.of(context).colorScheme.outlineVariant;
    return Padding(
      padding: const EdgeInsets.fromLTRB(12, 4, 12, 12),
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 768),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (controller.pendingNames.isNotEmpty)
                Padding(
                  padding: const EdgeInsets.only(left: 12, bottom: 6),
                  child: Wrap(
                    spacing: 6,
                    children: [
                      for (final name in controller.pendingNames)
                        Chip(
                          visualDensity: VisualDensity.compact,
                          label: Text(name),
                          avatar: const Icon(Icons.description_outlined, size: 16),
                        ),
                    ],
                  ),
                ),
              DecoratedBox(
                decoration: BoxDecoration(
                  color: dark ? DocumindTheme.pillDark : DocumindTheme.pillLight,
                  borderRadius: BorderRadius.circular(28),
                  border: Border.all(color: border),
                ),
                child: ListenableBuilder(
                  listenable: input,
                  builder: (context, _) {
                    final typed = input.text.trim().isNotEmpty || controller.pendingNames.isNotEmpty;
                    final showSend = controller.asking || typed;
                    final ink = dark ? Colors.white : const Color(0xFF0D0D0D);
                    final onInk = dark ? const Color(0xFF0D0D0D) : Colors.white;
                    return Row(
                      crossAxisAlignment: CrossAxisAlignment.end,
                      children: [
                        IconButton(
                          tooltip: 'Upload a PDF or document',
                          onPressed: controller.asking ? null : controller.pickAndUpload,
                          icon: const Icon(Icons.add_rounded),
                        ),
                        Expanded(
                          child: TextField(
                            key: const Key('composer'),
                            controller: input,
                            focusNode: focus,
                            minLines: 1,
                            maxLines: 6,
                            textInputAction: TextInputAction.newline,
                            decoration: const InputDecoration(
                              hintText: 'Ask anything',
                              border: InputBorder.none,
                              enabledBorder: InputBorder.none,
                              focusedBorder: InputBorder.none,
                              filled: false,
                              contentPadding: EdgeInsets.symmetric(horizontal: 4, vertical: 12),
                            ),
                          ),
                        ),
                        if (!showSend || _dictating)
                          IconButton(
                            key: const Key('dictate'),
                            tooltip: _dictating ? 'Stop dictation' : 'Dictate',
                            onPressed: controller.asking ? null : _dictate,
                            icon: Icon(
                              Icons.mic_none_rounded,
                              color: _dictating ? const Color(0xFFD32F2F) : null,
                            ),
                          ),
                        Padding(
                          padding: const EdgeInsets.all(6),
                          child: controller.asking
                              ? IconButton.filled(
                                  key: const Key('stop-button'),
                                  tooltip: 'Stop',
                                  style: IconButton.styleFrom(
                                    backgroundColor: ink,
                                    foregroundColor: onInk,
                                    shape: const CircleBorder(),
                                  ),
                                  onPressed: controller.stop,
                                  icon: const Icon(Icons.stop_rounded),
                                )
                              : typed
                                  ? IconButton.filled(
                                      key: const Key('send-button'),
                                      tooltip: 'Send',
                                      style: IconButton.styleFrom(
                                        backgroundColor: ink,
                                        foregroundColor: onInk,
                                        shape: const CircleBorder(),
                                      ),
                                      onPressed: onSend,
                                      icon: const Icon(Icons.arrow_upward_rounded),
                                    )
                                  : IconButton.filled(
                                      key: const Key('voice-call'),
                                      tooltip: 'Voice call',
                                      style: IconButton.styleFrom(
                                        backgroundColor: ink,
                                        foregroundColor: onInk,
                                        shape: const CircleBorder(),
                                      ),
                                      onPressed: _openCall,
                                      icon: const Icon(Icons.graphic_eq_rounded),
                                    ),
                        ),
                      ],
                    );
                  },
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class ModelMenu extends StatelessWidget {
  const ModelMenu({super.key, required this.controller});
  final AppController controller;

  @override
  Widget build(BuildContext context) {
    final current = kAgents.where((a) => a.id == controller.model).firstOrNull ?? kAgents.first;
    return PopupMenuButton<String>(
      tooltip: 'Model',
      onSelected: controller.setModel,
      itemBuilder: (context) => [
        for (final agent in kAgents)
          PopupMenuItem(
            value: agent.id,
            child: ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(agent.label),
              subtitle: Text(agent.blurb),
              dense: true,
            ),
          ),
      ],
      child: Chip(
        avatar: const Icon(Icons.auto_awesome_rounded, size: 16),
        label: Text(current.label),
        visualDensity: VisualDensity.compact,
      ),
    );
  }
}

class LangMenu extends StatelessWidget {
  const LangMenu({super.key, required this.controller});
  final AppController controller;

  @override
  Widget build(BuildContext context) {
    final code = controller.replyLanguage;
    final label = code == 'auto'
        ? 'Auto'
        : controller.languages.where((l) => l.code == code).map((l) => l.native).firstOrNull ?? code;
    return PopupMenuButton<String>(
      tooltip: 'Answer language',
      onSelected: controller.setLanguage,
      itemBuilder: (context) => [
        const PopupMenuItem(value: 'auto', child: Text('Auto — follow the question')),
        for (final lang in controller.languages)
          PopupMenuItem(value: lang.code, child: Text(lang.label)),
      ],
      child: Chip(
        avatar: const Icon(Icons.language_rounded, size: 16),
        label: Text(label),
        visualDensity: VisualDensity.compact,
      ),
    );
  }
}

class _TurnView extends StatelessWidget {
  const _TurnView({required this.controller, required this.turn});
  final AppController controller;
  final ChatTurn turn;

  @override
  Widget build(BuildContext context) {
    if (turn.isUser) return _UserBubble(turn: turn);
    return _AssistantCard(controller: controller, turn: turn);
  }
}

class _UserBubble extends StatelessWidget {
  const _UserBubble({required this.turn});
  final ChatTurn turn;

  @override
  Widget build(BuildContext context) {
    final dark = Theme.of(context).brightness == Brightness.dark;
    return Align(
      alignment: Alignment.centerRight,
      child: Container(
        constraints: const BoxConstraints(maxWidth: 560),
        margin: const EdgeInsets.only(left: 48, bottom: 14),
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 10),
        decoration: BoxDecoration(
          color: dark ? DocumindTheme.pillDark : DocumindTheme.pillLight,
          borderRadius: BorderRadius.circular(22),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(turn.content),
            if (turn.attachments.isNotEmpty)
              Padding(
                padding: const EdgeInsets.only(top: 6),
                child: Text(turn.attachments.join(', '), style: Theme.of(context).textTheme.bodySmall),
              ),
          ],
        ),
      ),
    );
  }
}

class _AssistantCard extends StatefulWidget {
  const _AssistantCard({required this.controller, required this.turn});
  final AppController controller;
  final ChatTurn turn;

  @override
  State<_AssistantCard> createState() => _AssistantCardState();
}

class _AssistantCardState extends State<_AssistantCard> {
  bool _imageReady = false;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final turn = widget.turn;
    final meta = turn.meta ?? const <String, dynamic>{};
    final generated = mapList(meta['generated_images']);
    final retrieved = mapList(meta['images']);
    final showProgress = turn.imagePlaceholder && (turn.streaming || !_imageReady);
    final suggestions = stringList(meta['suggestions'], limit: 4);
    final citations = mapList(meta['citations']);
    final trust = asMap(meta['trust_panel']);
    final agent = meta['active_agent']?.toString() ?? turn.status ?? 'Documind';
    return Align(
      alignment: Alignment.centerLeft,
      child: Container(
        constraints: const BoxConstraints(maxWidth: 760),
        margin: const EdgeInsets.only(bottom: 18),
        padding: const EdgeInsets.fromLTRB(0, 2, 0, 2),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if ((meta['label'] ?? '').toString().isNotEmpty)
              Padding(
                padding: const EdgeInsets.only(bottom: 4),
                child: Text(agent, style: theme.textTheme.labelMedium),
              ),
            if (turn.streaming && turn.content.isEmpty && !showProgress)
              TypingDots(label: turn.status ?? 'Writing'),
            if (showProgress)
              ImageProgress(
                serverPercent: turn.serverPercent,
                complete: !turn.streaming,
                onFinished: () {
                  if (mounted) setState(() => _imageReady = true);
                },
              ),
            if (turn.content.isNotEmpty && !showProgress)
              SelectionArea(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    MarkdownView(
                      text: turn.content,
                      onCopy: widget.controller.showToast,
                    ),
                    if (turn.streaming) const _StreamCaret(),
                  ],
                ),
              ),
            if (!showProgress && generated.isNotEmpty)
              ..._gallery(generated, generated: true),
            if (!turn.streaming && retrieved.isNotEmpty)
              ..._gallery(retrieved, generated: false),
            if (trust['summary'] != null)
              Padding(
                padding: const EdgeInsets.only(top: 8),
                child: Text(trust['summary'].toString(), style: theme.textTheme.bodySmall),
              ),
            if (citations.isNotEmpty) _Citations(citations: citations),
            if (!turn.streaming && turn.content.isNotEmpty) _Actions(controller: widget.controller, turn: turn),
            if (suggestions.isNotEmpty)
              Padding(
                padding: const EdgeInsets.only(top: 6),
                child: Wrap(
                  spacing: 6,
                  runSpacing: 6,
                  children: [
                    for (final suggestion in suggestions)
                      ActionChip(
                        label: Text(suggestion),
                        onPressed: () => widget.controller.ask(suggestion),
                      ),
                  ],
                ),
              ),
            if (meta['mode'] == 'error')
              TextButton.icon(
                onPressed: () => widget.controller.ask(turn.question ?? turn.content, regenerate: true),
                icon: const Icon(Icons.refresh_rounded),
                label: const Text('Try again'),
              ),
          ],
        ),
      ),
    );
  }

  List<Widget> _gallery(List<Map<String, dynamic>> images, {required bool generated}) {
    return [
      Padding(
        padding: const EdgeInsets.only(top: 8, bottom: 4),
        child: Text(generated ? 'Generated' : 'Pictures', style: Theme.of(context).textTheme.labelLarge),
      ),
      for (var i = 0; i < images.length; i++)
        Padding(
          padding: const EdgeInsets.only(bottom: 8),
          child: ChatImage(
            url: images[i]['url']?.toString() ?? '',
            caption: images[i]['prompt']?.toString() ?? images[i]['title']?.toString(),
            heroTag: '${widget.turn.id}-$generated-$i',
          ),
        ),
    ];
  }
}

class _StreamCaret extends StatefulWidget {
  const _StreamCaret();

  @override
  State<_StreamCaret> createState() => _StreamCaretState();
}

class _StreamCaretState extends State<_StreamCaret> with SingleTickerProviderStateMixin {
  late final AnimationController _blink = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 700),
  )..repeat(reverse: true);

  @override
  void dispose() {
    _blink.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return FadeTransition(
      opacity: _blink,
      child: Container(
        width: 8,
        height: 16,
        margin: const EdgeInsets.only(top: 4),
        decoration: BoxDecoration(
          color: Theme.of(context).colorScheme.primary,
          borderRadius: BorderRadius.circular(2),
        ),
      ),
    );
  }
}

class _Citations extends StatelessWidget {
  const _Citations({required this.citations});
  final List<Map<String, dynamic>> citations;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 8),
      child: Wrap(
        spacing: 6,
        runSpacing: 6,
        children: [
          for (final cite in citations.take(6))
            Chip(
              visualDensity: VisualDensity.compact,
              label: Text(cite['title']?.toString() ?? cite['source']?.toString() ?? 'Source'),
            ),
        ],
      ),
    );
  }
}

class _Actions extends StatelessWidget {
  const _Actions({required this.controller, required this.turn});
  final AppController controller;
  final ChatTurn turn;

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        IconButton(
          tooltip: 'Copy',
          visualDensity: VisualDensity.compact,
          onPressed: () async {
            await Clipboard.setData(ClipboardData(text: turn.content));
            controller.showToast('Copied');
          },
          icon: const Icon(Icons.copy_rounded, size: 18),
        ),
        IconButton(
          tooltip: 'Share',
          visualDensity: VisualDensity.compact,
          onPressed: () => SharePlus.instance.share(
            ShareParams(text: turn.content, subject: turn.question ?? 'Documind'),
          ),
          icon: const Icon(Icons.share_rounded, size: 18),
        ),
        IconButton(
          tooltip: 'Helpful',
          visualDensity: VisualDensity.compact,
          onPressed: () => controller.feedback(turn, 'up'),
          icon: const Icon(Icons.thumb_up_alt_outlined, size: 18),
        ),
        IconButton(
          tooltip: 'Not helpful',
          visualDensity: VisualDensity.compact,
          onPressed: () => controller.feedback(turn, 'down'),
          icon: const Icon(Icons.thumb_down_alt_outlined, size: 18),
        ),
        IconButton(
          tooltip: 'Regenerate',
          visualDensity: VisualDensity.compact,
          onPressed: () => controller.ask(turn.question ?? '', regenerate: true),
          icon: const Icon(Icons.refresh_rounded, size: 18),
        ),
        PopupMenuButton<String>(
          tooltip: 'Export',
          onSelected: (format) async {
            final exp = await controller.exportAnswer(turn, format);
            if (exp == null) return;
            final content = exp['content']?.toString();
            if (content != null) {
              await SharePlus.instance.share(ShareParams(
                text: content,
                subject: exp['filename']?.toString() ?? 'Documind',
              ));
              return;
            }
            final b64 = exp['content_base64']?.toString();
            if (b64 == null) return;
            await SharePlus.instance.share(ShareParams(
              files: [
                XFile.fromData(
                  base64Decode(b64),
                  name: exp['filename']?.toString() ?? 'answer.pdf',
                  mimeType: exp['mime']?.toString() ?? 'application/pdf',
                ),
              ],
            ));
          },
          itemBuilder: (context) => const [
            PopupMenuItem(value: 'markdown', child: Text('Markdown')),
            PopupMenuItem(value: 'pdf', child: Text('PDF')),
            PopupMenuItem(value: 'share_card', child: Text('Share card')),
          ],
          icon: const Icon(Icons.ios_share_rounded, size: 18),
        ),
      ],
    );
  }
}
