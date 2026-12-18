import 'package:material_ui/material_ui.dart';

import 'controller.dart';

class DocumentsPage extends StatefulWidget {
  const DocumentsPage({super.key, required this.controller});
  final AppController controller;

  @override
  State<DocumentsPage> createState() => _DocumentsPageState();
}

class _DocumentsPageState extends State<DocumentsPage> {
  final _name = TextEditingController(text: 'notes.txt');
  final _text = TextEditingController();

  @override
  void initState() {
    super.initState();
    widget.controller.refreshUploads();
  }

  @override
  void dispose() {
    _name.dispose();
    _text.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final docs = widget.controller.uploads;
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
      children: [
        Text('Documents', style: Theme.of(context).textTheme.headlineMedium),
        const SizedBox(height: 6),
        const Text(
          'PDF, Word, text and images. Guest uploads stay in server memory for this session. Images are read with the server OCR endpoint, then only the text is indexed.',
        ),
        const SizedBox(height: 12),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            FilledButton.icon(
              onPressed: widget.controller.pickAndUpload,
              icon: const Icon(Icons.upload_file_rounded),
              label: const Text('Upload'),
            ),
            OutlinedButton(
              onPressed: widget.controller.clearSession,
              child: const Text('Clear session'),
            ),
          ],
        ),
        const SizedBox(height: 16),
        if (docs.isEmpty)
          const Text('Nothing uploaded in this session yet.')
        else
          for (final doc in docs)
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: const Icon(Icons.description_outlined),
              title: Text(doc['title']?.toString() ?? doc['source']?.toString() ?? 'Document'),
              subtitle: Text('${doc['characters'] ?? ''} characters'),
              onTap: () {
                final source = doc['source']?.toString();
                widget.controller.ask(
                  'Summarise this document: key points, important details and conclusions.',
                  source: source,
                );
              },
            ),
        const SizedBox(height: 16),
        Text('Paste text', style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        TextField(controller: _name, decoration: const InputDecoration(labelText: 'Filename')),
        const SizedBox(height: 8),
        TextField(
          controller: _text,
          minLines: 4,
          maxLines: 8,
          decoration: const InputDecoration(labelText: 'Text'),
        ),
        const SizedBox(height: 8),
        FilledButton.tonal(
          onPressed: () async {
            await widget.controller.uploadPastedText(_name.text, _text.text);
            _text.clear();
          },
          child: const Text('Index pasted text'),
        ),
      ],
    );
  }
}
