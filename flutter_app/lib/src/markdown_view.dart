import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

/// Chat markdown: headings, lists, quotes, fenced code, and inline
/// bold / italic / code / links. Enough for Documind answers without
/// pulling in a markdown package.
class MarkdownView extends StatelessWidget {
  const MarkdownView({super.key, required this.text, this.onCopy});

  final String text;
  final void Function(String message)? onCopy;

  @override
  Widget build(BuildContext context) {
    final blocks = parseMarkdown(text);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        for (var i = 0; i < blocks.length; i++)
          Padding(
            padding: EdgeInsets.only(top: i == 0 ? 0 : 8),
            child: _BlockView(block: blocks[i], onCopy: onCopy),
          ),
      ],
    );
  }
}

class MdBlock {
  const MdBlock.paragraph(this.inlines) : kind = 'p', code = null, lang = null, level = 0;
  const MdBlock.heading(this.inlines, this.level) : kind = 'h', code = null, lang = null;
  const MdBlock.code(this.code, this.lang) : kind = 'code', inlines = const [], level = 0;
  const MdBlock.quote(this.inlines) : kind = 'quote', code = null, lang = null, level = 0;
  const MdBlock.bullet(this.inlines) : kind = 'ul', code = null, lang = null, level = 0;
  const MdBlock.number(this.inlines, this.level) : kind = 'ol', code = null, lang = null;

  final String kind;
  final List<MdInline> inlines;
  final String? code;
  final String? lang;
  final int level;
}

class MdInline {
  const MdInline(this.text, {this.bold = false, this.italic = false, this.code = false, this.href});
  final String text;
  final bool bold;
  final bool italic;
  final bool code;
  final String? href;
}

List<MdBlock> parseMarkdown(String source) {
  final lines = source.replaceAll('\r\n', '\n').split('\n');
  final blocks = <MdBlock>[];
  final buffer = <String>[];

  void flushParagraph() {
    if (buffer.isEmpty) return;
    final text = buffer.join('\n').trim();
    buffer.clear();
    if (text.isNotEmpty) blocks.add(MdBlock.paragraph(parseInlines(text)));
  }

  var i = 0;
  while (i < lines.length) {
    final line = lines[i];
    if (line.trimLeft().startsWith('```')) {
      flushParagraph();
      final lang = line.trim().substring(3).trim();
      final code = <String>[];
      i++;
      while (i < lines.length && !lines[i].trimLeft().startsWith('```')) {
        code.add(lines[i]);
        i++;
      }
      blocks.add(MdBlock.code(code.join('\n'), lang.isEmpty ? null : lang));
      i++;
      continue;
    }
    if (line.trim().isEmpty) {
      flushParagraph();
      i++;
      continue;
    }
    final heading = RegExp(r'^(#{1,3})\s+(.*)$').firstMatch(line);
    if (heading != null) {
      flushParagraph();
      blocks.add(MdBlock.heading(parseInlines(heading.group(2)!.trim()), heading.group(1)!.length));
      i++;
      continue;
    }
    if (line.startsWith('> ')) {
      flushParagraph();
      blocks.add(MdBlock.quote(parseInlines(line.substring(2).trim())));
      i++;
      continue;
    }
    final bullet = RegExp(r'^\s*[-*]\s+(.*)$').firstMatch(line);
    if (bullet != null) {
      flushParagraph();
      blocks.add(MdBlock.bullet(parseInlines(bullet.group(1)!.trim())));
      i++;
      continue;
    }
    final numbered = RegExp(r'^\s*(\d+)[.)]\s+(.*)$').firstMatch(line);
    if (numbered != null) {
      flushParagraph();
      blocks.add(MdBlock.number(parseInlines(numbered.group(2)!.trim()), int.tryParse(numbered.group(1)!) ?? 1));
      i++;
      continue;
    }
    buffer.add(line.trimRight());
    i++;
  }
  flushParagraph();
  if (blocks.isEmpty) blocks.add(MdBlock.paragraph(parseInlines(source)));
  return blocks;
}

List<MdInline> parseInlines(String text) {
  final pattern = RegExp(
    r'(\*\*[^*\n]+\*\*)|(\*[^*\n]+\*)|(`[^`\n]+`)|(\[([^\]\n]{1,200})\]\((https?:\/\/[^\s)]+)\))|(https?:\/\/[^\s<>)\]]+)',
  );
  final out = <MdInline>[];
  var cursor = 0;
  for (final match in pattern.allMatches(text)) {
    if (match.start > cursor) {
      out.add(MdInline(text.substring(cursor, match.start)));
    }
    final token = match.group(0)!;
    if (token.startsWith('**')) {
      out.add(MdInline(token.substring(2, token.length - 2), bold: true));
    } else if (token.startsWith('*')) {
      out.add(MdInline(token.substring(1, token.length - 1), italic: true));
    } else if (token.startsWith('`')) {
      out.add(MdInline(token.substring(1, token.length - 1), code: true));
    } else if (match.group(4) != null) {
      out.add(MdInline(match.group(5)!, href: match.group(6)));
    } else {
      out.add(MdInline(token, href: token));
    }
    cursor = match.end;
  }
  if (cursor < text.length) out.add(MdInline(text.substring(cursor)));
  return out;
}

class _BlockView extends StatelessWidget {
  const _BlockView({required this.block, this.onCopy});
  final MdBlock block;
  final void Function(String message)? onCopy;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    switch (block.kind) {
      case 'code':
        return _CodeBlock(code: block.code ?? '', lang: block.lang, onCopy: onCopy);
      case 'h':
        final style = block.level == 1
            ? theme.textTheme.titleLarge
            : theme.textTheme.titleMedium;
        return Text.rich(TextSpan(children: _spans(context, block.inlines, style)));
      case 'quote':
        return Container(
          padding: const EdgeInsets.fromLTRB(12, 8, 12, 8),
          decoration: BoxDecoration(
            border: Border(left: BorderSide(color: theme.colorScheme.primary, width: 3)),
            color: theme.colorScheme.surfaceContainerHighest.withValues(alpha: 0.35),
            borderRadius: const BorderRadius.horizontal(right: Radius.circular(10)),
          ),
          child: Text.rich(TextSpan(children: _spans(context, block.inlines, theme.textTheme.bodyMedium))),
        );
      case 'ul':
      case 'ol':
        final marker = block.kind == 'ol' ? '${block.level}.' : '•';
        return Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            SizedBox(
              width: 28,
              child: Text(marker, style: theme.textTheme.bodyLarge?.copyWith(color: theme.colorScheme.primary)),
            ),
            Expanded(
              child: Text.rich(TextSpan(children: _spans(context, block.inlines, theme.textTheme.bodyLarge))),
            ),
          ],
        );
      default:
        return Text.rich(
          TextSpan(children: _spans(context, block.inlines, theme.textTheme.bodyLarge)),
        );
    }
  }
}

List<InlineSpan> _spans(BuildContext context, List<MdInline> inlines, TextStyle? base) {
  final theme = Theme.of(context);
  final codeStyle = (base ?? const TextStyle()).copyWith(
    fontFamily: 'monospace',
    fontSize: (base?.fontSize ?? 15) * 0.92,
    backgroundColor: theme.colorScheme.surfaceContainerHighest.withValues(alpha: 0.7),
  );
  return [
    for (final inline in inlines)
      if (inline.href != null)
        WidgetSpan(
          alignment: PlaceholderAlignment.baseline,
          baseline: TextBaseline.alphabetic,
          child: GestureDetector(
            onTap: () => _open(inline.href!),
            child: Text(
              inline.text,
              style: (base ?? const TextStyle()).copyWith(
                color: theme.colorScheme.primary,
                decoration: TextDecoration.underline,
                decorationColor: theme.colorScheme.primary,
              ),
            ),
          ),
        )
      else
        TextSpan(
          text: inline.text,
          style: inline.code
              ? codeStyle
              : base?.copyWith(
                  fontWeight: inline.bold ? FontWeight.w700 : base.fontWeight,
                  fontStyle: inline.italic ? FontStyle.italic : FontStyle.normal,
                ),
        ),
  ];
}

Future<void> _open(String href) async {
  final uri = Uri.tryParse(href);
  if (uri == null) return;
  if (await canLaunchUrl(uri)) {
    await launchUrl(uri, mode: LaunchMode.externalApplication);
  }
}

final _codeToken = RegExp(
  r'''(//[^\n]*|#(?!!).*)|("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|\b(\d+(?:\.\d+)?)\b|\b(def|class|return|if|else|elif|for|while|import|from|as|const|let|var|function|async|await|public|private|void|int|str|True|False|None|null|true|false|in|not|and|or)\b''',
);

List<TextSpan> highlightCode(String code) {
  final spans = <TextSpan>[];
  var cursor = 0;
  for (final match in _codeToken.allMatches(code)) {
    if (match.start > cursor) {
      spans.add(TextSpan(text: code.substring(cursor, match.start)));
    }
    final text = match.group(0)!;
    Color color = const Color(0xFF8FCBB0);
    if (match.group(1) != null) {
      color = const Color(0xFF8AA396);
    } else if (match.group(2) != null) {
      color = const Color(0xFFF0B089);
    } else if (match.group(3) != null) {
      color = const Color(0xFFE7C27D);
    }
    spans.add(TextSpan(text: text, style: TextStyle(color: color)));
    cursor = match.end;
  }
  if (cursor < code.length) spans.add(TextSpan(text: code.substring(cursor)));
  if (spans.isEmpty) spans.add(TextSpan(text: code));
  return spans;
}

class _CodeBlock extends StatelessWidget {
  const _CodeBlock({required this.code, this.lang, this.onCopy});
  final String code;
  final String? lang;
  final void Function(String message)? onCopy;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final dark = theme.brightness == Brightness.dark;
    return Container(
      width: double.infinity,
      decoration: BoxDecoration(
        color: dark ? const Color(0xFF0E1210) : const Color(0xFF1C2420),
        borderRadius: BorderRadius.circular(14),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 6, 4, 0),
            child: Row(
              children: [
                Text(
                  (lang ?? 'code').toUpperCase(),
                  style: theme.textTheme.labelSmall?.copyWith(
                    color: const Color(0xFFB7C4BC),
                    letterSpacing: 0.6,
                  ),
                ),
                const Spacer(),
                IconButton(
                  tooltip: 'Copy code',
                  visualDensity: VisualDensity.compact,
                  onPressed: () async {
                    await Clipboard.setData(ClipboardData(text: code));
                    onCopy?.call('Code copied');
                  },
                  icon: const Icon(Icons.copy_rounded, size: 16, color: Color(0xFFD7E3DC)),
                ),
              ],
            ),
          ),
          SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            padding: const EdgeInsets.fromLTRB(12, 0, 12, 12),
            child: SelectableText.rich(
              TextSpan(
                style: const TextStyle(
                  fontFamily: 'monospace',
                  fontSize: 13.5,
                  height: 1.45,
                  color: Color(0xFFE7F2EC),
                ),
                children: highlightCode(code),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
