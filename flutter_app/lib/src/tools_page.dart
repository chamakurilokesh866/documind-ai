import 'package:material_ui/material_ui.dart';

import 'client.dart';
import 'controller.dart';
import 'models.dart';

class ToolsPage extends StatefulWidget {
  const ToolsPage({super.key, required this.controller});
  final AppController controller;

  @override
  State<ToolsPage> createState() => _ToolsPageState();
}

class _ToolsPageState extends State<ToolsPage> {
  String _tool = 'xray';
  final _text = TextEditingController();
  final _job = TextEditingController();
  final _link = TextEditingController();
  bool _busy = false;
  String? _error;
  Map<String, dynamic>? _result;

  @override
  void dispose() {
    _text.dispose();
    _job.dispose();
    _link.dispose();
    super.dispose();
  }

  Future<void> _run() async {
    setState(() {
      _busy = true;
      _error = null;
      _result = null;
    });
    try {
      final session = widget.controller.sessionId;
      final Map<String, dynamic> body;
      final String path;
      switch (_tool) {
        case 'cv':
          path = '/api/cv-match';
          body = {'cv_text': _text.text, 'job_text': _job.text, 'session_id': session};
        case 'exam':
          path = '/api/exam';
          body = {'text': _text.text, 'session_id': session};
        case 'study':
          path = '/api/study';
          body = {
            'text': _text.text,
            'topic': _text.text,
            'session_id': session,
            'language': widget.controller.replyLanguage,
            'count': 6,
          };
        case 'team':
          path = '/api/team';
          body = {
            'task': _text.text,
            'session_id': session,
            'reply_language': widget.controller.replyLanguage,
          };
        case 'compare':
          path = '/api/compare';
          body = {
            'question': _text.text,
            'session_id': session,
            'reply_language': widget.controller.replyLanguage,
            'agents': ['documind-1b', 'researchmind-1b'],
          };
        default:
          path = '/api/xray';
          body = {'text': _text.text, 'session_id': session};
      }
      final data = await widget.controller.post(path, body);
      if (mounted) setState(() => _result = data);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _addLink() async {
    final url = _link.text.trim();
    if (url.isEmpty) return;
    setState(() => _busy = true);
    await widget.controller.addLink(url);
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
      children: [
        Text('Tools', style: Theme.of(context).textTheme.headlineMedium),
        const SizedBox(height: 8),
        const Text('Document X-ray, CV match, flashcards, study quizzes, agent team and compare.'),
        const SizedBox(height: 12),
        DropdownButtonFormField<String>(
          initialValue: _tool,
          decoration: const InputDecoration(labelText: 'Tool'),
          items: const [
            DropdownMenuItem(value: 'xray', child: Text('Document X-ray')),
            DropdownMenuItem(value: 'cv', child: Text('CV ↔ job match')),
            DropdownMenuItem(value: 'exam', child: Text('Exam flashcards')),
            DropdownMenuItem(value: 'study', child: Text('Study quiz')),
            DropdownMenuItem(value: 'team', child: Text('Agent team')),
            DropdownMenuItem(value: 'compare', child: Text('Compare agents')),
            DropdownMenuItem(value: 'link', child: Text('Add a web page')),
          ],
          onChanged: (v) => setState(() {
            _tool = v ?? 'xray';
            _result = null;
            _error = null;
          }),
        ),
        const SizedBox(height: 12),
        if (_tool == 'link') ...[
          TextField(
            controller: _link,
            decoration: const InputDecoration(labelText: 'https://…'),
            keyboardType: TextInputType.url,
          ),
          const SizedBox(height: 8),
          FilledButton(onPressed: _busy ? null : _addLink, child: const Text('Read this page')),
        ] else ...[
          TextField(
            controller: _text,
            minLines: 4,
            maxLines: 8,
            decoration: InputDecoration(
              labelText: _tool == 'cv'
                  ? 'Your CV (leave empty to use an upload)'
                  : _tool == 'team' || _tool == 'compare'
                      ? 'Task or question'
                      : 'Paste text, or leave empty to use your upload',
            ),
          ),
          if (_tool == 'cv') ...[
            const SizedBox(height: 8),
            TextField(
              controller: _job,
              minLines: 3,
              maxLines: 6,
              decoration: const InputDecoration(labelText: 'Job description'),
            ),
          ],
          const SizedBox(height: 8),
          FilledButton(onPressed: _busy ? null : _run, child: Text(_busy ? 'Working…' : 'Run')),
        ],
        if (_error != null)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
          ),
        if (_result != null) _Result(data: _result!, onAsk: widget.controller.ask),
      ],
    );
  }
}

class _Result extends StatelessWidget {
  const _Result({required this.data, required this.onAsk});
  final Map<String, dynamic> data;
  final Future<void> Function(String question) onAsk;

  @override
  Widget build(BuildContext context) {
    final xray = asMap(data['xray']);
    final match = asMap(data['match']);
    final exam = asMap(data['exam']);
    final study = asMap(data['study']);
    final compare = asMap(data['compare']);
    final team = asMap(data['team']);
    return Padding(
      padding: const EdgeInsets.only(top: 16),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          if (xray.isNotEmpty) ..._sections(xray, const ['summary', 'dates', 'amounts', 'entities', 'risks', 'missing']),
          if (match.isNotEmpty) ...[
            Text('Match ${match['match_pct'] ?? ''}%', style: Theme.of(context).textTheme.titleMedium),
            ..._sections(match, const ['present_skills', 'missing_skills', 'interview_prep']),
          ],
          if (exam.isNotEmpty)
            for (final card in mapList(exam['flashcards']).take(12))
              _Flip(front: card['front']?.toString() ?? '', back: card['back']?.toString() ?? ''),
          if (study.isNotEmpty) ...[
            for (final card in mapList(study['mcqs']).take(8))
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(card['question']?.toString() ?? ''),
                subtitle: Text((card['options'] is List) ? (card['options'] as List).join(' · ') : ''),
              ),
            for (final card in mapList(study['flashcards']).take(8))
              _Flip(front: card['front']?.toString() ?? '', back: card['back']?.toString() ?? ''),
          ],
          if (compare.isNotEmpty)
            for (final row in mapList(compare['results']))
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(row['agent']?.toString() ?? ''),
                subtitle: Text(row['answer']?.toString() ?? '', maxLines: 6, overflow: TextOverflow.ellipsis),
              ),
          if (team['final_answer'] != null)
            Text(team['final_answer'].toString(), style: Theme.of(context).textTheme.titleMedium),
          if (team['steps'] is List)
            for (final step in mapList(team['steps']))
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(step['role']?.toString() ?? step['agent']?.toString() ?? 'Step'),
                subtitle: Text(step['answer']?.toString() ?? '', maxLines: 6, overflow: TextOverflow.ellipsis),
              ),
          if (xray['answerable_questions'] is List)
            Wrap(
              spacing: 6,
              children: [
                for (final q in stringList(xray['answerable_questions'], limit: 4))
                  ActionChip(label: Text(q), onPressed: () => onAsk(q)),
              ],
            ),
        ],
      ),
    );
  }

  List<Widget> _sections(Map<String, dynamic> source, List<String> keys) {
    final out = <Widget>[];
    for (final key in keys) {
      final value = source[key];
      if (value is List && value.isNotEmpty) {
        out.add(Text(key.replaceAll('_', ' '), style: const TextStyle(fontWeight: FontWeight.w600)));
        for (final item in value.take(8)) {
          out.add(Text('• ${item is Map ? (item['rewrite'] ?? item['text'] ?? item) : item}'));
        }
      } else if (value is String && value.trim().isNotEmpty) {
        out.add(Text(value));
      }
    }
    return out;
  }
}

class _Flip extends StatefulWidget {
  const _Flip({required this.front, required this.back});
  final String front;
  final String back;

  @override
  State<_Flip> createState() => _FlipState();
}

class _FlipState extends State<_Flip> {
  bool _back = false;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: InkWell(
        onTap: () => setState(() => _back = !_back),
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Text(_back ? widget.back : widget.front),
        ),
      ),
    );
  }
}
