import 'dart:convert';

import 'package:material_ui/material_ui.dart';
import 'package:share_plus/share_plus.dart';

import 'client.dart';
import 'controller.dart';
import 'models.dart';

class StudioPage extends StatefulWidget {
  const StudioPage({super.key, required this.controller});
  final AppController controller;

  @override
  State<StudioPage> createState() => _StudioPageState();
}

class _StudioPageState extends State<StudioPage> {
  final _prompt = TextEditingController();
  bool _document = true;
  String _template = 'report';
  String _format = 'pdf';
  String _kind = 'email';
  String _tone = 'formal';
  bool _busy = false;
  String? _error;
  Map<String, dynamic>? _doc;
  Map<String, dynamic>? _draft;
  List<Map<String, dynamic>> _templates = const [
    {'id': 'report', 'label': 'Report'},
    {'id': 'resume', 'label': 'Resume'},
    {'id': 'cover_letter', 'label': 'Cover letter'},
    {'id': 'letter_formal', 'label': 'Formal letter'},
    {'id': 'letter_gov', 'label': 'Government letter'},
    {'id': 'invoice', 'label': 'Invoice'},
    {'id': 'meeting_minutes', 'label': 'Meeting minutes'},
    {'id': 'proposal', 'label': 'Proposal'},
    {'id': 'assignment', 'label': 'Assignment'},
    {'id': 'notes', 'label': 'Study notes'},
  ];

  @override
  void initState() {
    super.initState();
    _loadMeta();
  }

  @override
  void dispose() {
    _prompt.dispose();
    super.dispose();
  }

  Future<void> _loadMeta() async {
    try {
      final meta = await widget.controller.get('/api/studio/meta');
      final templates = mapList(meta['templates']);
      if (templates.isNotEmpty && mounted) setState(() => _templates = templates);
    } on ApiException {
      // Fall back to the built-in template list.
    }
  }

  Future<void> _run() async {
    final prompt = _prompt.text.trim();
    if (prompt.isEmpty) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      if (_document) {
        final body = await widget.controller.post('/api/studio/document', {
          'prompt': prompt,
          'template': _template,
          'format': _format,
          'formats': [_format, 'md', 'html'],
          'reply_language': widget.controller.replyLanguage,
          'session_id': widget.controller.sessionId,
        });
        if (mounted) setState(() => _doc = asMap(body['document']));
      } else {
        final body = await widget.controller.post('/api/studio/draft', {
          'prompt': prompt,
          'kind': _kind,
          'tone': _tone,
          'reply_language': widget.controller.replyLanguage,
          'session_id': widget.controller.sessionId,
        });
        if (mounted) setState(() => _draft = asMap(body['draft']));
      }
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _download(Map<String, dynamic> file) async {
    try {
      final bytes = await widget.controller.download(file['url']?.toString() ?? '');
      await SharePlus.instance.share(ShareParams(
        files: [
          XFile.fromData(
            bytes,
            name: file['filename']?.toString() ?? 'document',
            mimeType: file['mime']?.toString(),
          ),
        ],
      ));
    } on ApiException catch (error) {
      widget.controller.showToast(error.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
      children: [
        Text('Studio', style: Theme.of(context).textTheme.headlineMedium),
        const SizedBox(height: 6),
        const Text('Draft a document or a message. Files from the server stay available for about an hour.'),
        const SizedBox(height: 12),
        SegmentedButton<bool>(
          segments: const [
            ButtonSegment(value: true, label: Text('Document')),
            ButtonSegment(value: false, label: Text('Message')),
          ],
          selected: {_document},
          onSelectionChanged: (value) => setState(() => _document = value.first),
        ),
        const SizedBox(height: 12),
        TextField(
          controller: _prompt,
          minLines: 3,
          maxLines: 8,
          decoration: InputDecoration(
            labelText: _document ? 'What should the document cover?' : 'What should the message say?',
          ),
        ),
        const SizedBox(height: 12),
        if (_document) ...[
          DropdownButtonFormField<String>(
            initialValue: _template,
            decoration: const InputDecoration(labelText: 'Template'),
            items: [
              for (final item in _templates)
                DropdownMenuItem(value: item['id']?.toString(), child: Text(item['label']?.toString() ?? '')),
            ],
            onChanged: (v) => setState(() => _template = v ?? 'report'),
          ),
          const SizedBox(height: 8),
          DropdownButtonFormField<String>(
            initialValue: _format,
            decoration: const InputDecoration(labelText: 'Format'),
            items: const [
              DropdownMenuItem(value: 'pdf', child: Text('PDF')),
              DropdownMenuItem(value: 'docx', child: Text('Word')),
              DropdownMenuItem(value: 'pptx', child: Text('PowerPoint')),
              DropdownMenuItem(value: 'xlsx', child: Text('Excel')),
              DropdownMenuItem(value: 'md', child: Text('Markdown')),
              DropdownMenuItem(value: 'html', child: Text('HTML')),
            ],
            onChanged: (v) => setState(() => _format = v ?? 'pdf'),
          ),
        ] else ...[
          DropdownButtonFormField<String>(
            initialValue: _kind,
            decoration: const InputDecoration(labelText: 'Kind'),
            items: const [
              DropdownMenuItem(value: 'email', child: Text('Email')),
              DropdownMenuItem(value: 'whatsapp', child: Text('WhatsApp')),
              DropdownMenuItem(value: 'sms', child: Text('SMS')),
              DropdownMenuItem(value: 'linkedin', child: Text('LinkedIn')),
              DropdownMenuItem(value: 'letter', child: Text('Formal letter')),
            ],
            onChanged: (v) => setState(() => _kind = v ?? 'email'),
          ),
          const SizedBox(height: 8),
          DropdownButtonFormField<String>(
            initialValue: _tone,
            decoration: const InputDecoration(labelText: 'Tone'),
            items: const [
              DropdownMenuItem(value: 'formal', child: Text('Formal')),
              DropdownMenuItem(value: 'friendly', child: Text('Friendly')),
              DropdownMenuItem(value: 'short', child: Text('Short')),
            ],
            onChanged: (v) => setState(() => _tone = v ?? 'formal'),
          ),
        ],
        const SizedBox(height: 12),
        FilledButton(
          onPressed: _busy ? null : _run,
          child: Text(_busy ? 'Working…' : 'Create'),
        ),
        if (_error != null)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
          ),
        if (_doc != null) _DocResult(doc: _doc!, onDownload: _download),
        if (_draft != null) _DraftResult(draft: _draft!),
      ],
    );
  }
}

class _DocResult extends StatelessWidget {
  const _DocResult({required this.doc, required this.onDownload});
  final Map<String, dynamic> doc;
  final Future<void> Function(Map<String, dynamic> file) onDownload;

  @override
  Widget build(BuildContext context) {
    final preview = asMap(doc['preview']);
    final files = mapList(doc['files']);
    return Card(
      margin: const EdgeInsets.only(top: 16),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(doc['title']?.toString() ?? 'Document', style: Theme.of(context).textTheme.titleMedium),
            Text(doc['template_label']?.toString() ?? ''),
            if (preview['excerpt'] != null) Text(preview['excerpt'].toString()),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              children: [
                for (final file in files)
                  FilledButton.tonal(
                    onPressed: () => onDownload(file),
                    child: Text(file['label']?.toString() ?? 'Download'),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _DraftResult extends StatelessWidget {
  const _DraftResult({required this.draft});
  final Map<String, dynamic> draft;

  @override
  Widget build(BuildContext context) {
    final subject = draft['subject']?.toString() ?? '';
    final body = draft['body']?.toString() ?? jsonEncode(draft);
    return Card(
      margin: const EdgeInsets.only(top: 16),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (subject.isNotEmpty) Text(subject, style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 6),
            SelectableText(body),
            TextButton(
              onPressed: () => SharePlus.instance.share(ShareParams(text: body, subject: subject)),
              child: const Text('Share'),
            ),
          ],
        ),
      ),
    );
  }
}
