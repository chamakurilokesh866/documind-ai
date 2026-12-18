import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import 'client.dart';
import 'controller.dart';
import 'models.dart';

class StudentPage extends StatefulWidget {
  const StudentPage({super.key, required this.controller});
  final AppController controller;

  @override
  State<StudentPage> createState() => _StudentPageState();
}

class _StudentPageState extends State<StudentPage> {
  Map<String, dynamic>? _meta;
  String _tab = 'schemes';
  String? _error;
  bool _busy = false;
  Map<String, dynamic>? _result;

  static const _tabs = [
    ('profile', 'Profile'),
    ('schemes', 'Scholarships'),
    ('college', 'College'),
    ('plan', 'Exams'),
    ('internship', 'Jobs'),
    ('abroad', 'Abroad'),
    ('career', 'Career'),
  ];

  AppController get c => widget.controller;

  @override
  void initState() {
    super.initState();
    _loadMeta();
  }

  Future<void> _loadMeta() async {
    try {
      final meta = await c.get('/api/student/meta');
      if (mounted) setState(() => _meta = meta);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    }
  }

  Future<void> _run(String path, Map<String, dynamic> body) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final data = await c.post(path, {...body, 'client_id': c.sessionId});
      if (mounted) setState(() => _result = data);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final meta = _meta;
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
      children: [
        Text('Student hub', style: Theme.of(context).textTheme.headlineMedium),
        const SizedBox(height: 6),
        Text(
          'College predictor, scholarships and exam plans. Your profile stays on this device.',
          style: Theme.of(context).textTheme.bodyMedium,
        ),
        const SizedBox(height: 12),
        Wrap(
          spacing: 6,
          runSpacing: 6,
          children: [
            for (final tab in _tabs)
              ChoiceChip(
                label: Text(tab.$2),
                selected: _tab == tab.$1,
                onSelected: (_) => setState(() {
                  _tab = tab.$1;
                  _result = null;
                  _error = null;
                }),
              ),
          ],
        ),
        const SizedBox(height: 16),
        if (meta == null && _error == null) const LinearProgressIndicator(),
        if (_error != null) Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
        if (_busy) const Padding(padding: EdgeInsets.only(bottom: 12), child: LinearProgressIndicator()),
        if (meta != null) _panel(meta),
      ],
    );
  }

  Widget _panel(Map<String, dynamic> meta) {
    switch (_tab) {
      case 'profile':
        return _ProfileForm(
          meta: meta,
          initial: c.studentProfile,
          consent: c.studentConsent,
          onSave: (profile, consent) async {
            await c.saveStudentProfile(profile, consent: consent);
            c.showToast('Profile saved on this device');
            setState(() => _tab = 'schemes');
          },
          onDelete: () async {
            await c.clearStudentProfile();
            c.showToast('Profile deleted');
            setState(() {});
          },
        );
      case 'schemes':
        return _Schemes(
          disclaimer: _result?['disclaimer']?.toString(),
          rows: mapList(_result?['results']),
          loaded: _result != null,
          onLoad: () => _run('/api/student/schemes', {'profile': c.profileForRequest}),
        );
      case 'college':
        return _College(
          meta: meta,
          result: _result,
          onPredict: (rank, category, gender) => _run('/api/student/predict', {
            'rank': int.tryParse(rank) ?? rank,
            'category': category,
            'gender': gender,
            'profile': c.profileForRequest,
          }),
        );
      case 'plan':
        return _Plan(
          meta: meta,
          result: _result,
          onBuild: (examDate, hours, subjects) => _run('/api/student/plan', {
            'exam_date': examDate,
            'hours_per_day': int.tryParse(hours) ?? 4,
            'subjects': subjects.split(',').map((s) => s.trim()).where((s) => s.isNotEmpty).toList(),
          }),
        );
      default:
        final links = asMap(asMap(meta['links'])[_tab]);
        return _LinkCard(info: links);
    }
  }
}

class _ProfileForm extends StatefulWidget {
  const _ProfileForm({
    required this.meta,
    required this.initial,
    required this.consent,
    required this.onSave,
    required this.onDelete,
  });
  final Map<String, dynamic> meta;
  final Map<String, dynamic> initial;
  final bool consent;
  final Future<void> Function(Map<String, dynamic> profile, bool consent) onSave;
  final Future<void> Function() onDelete;

  @override
  State<_ProfileForm> createState() => _ProfileFormState();
}

class _ProfileFormState extends State<_ProfileForm> {
  late String level = widget.initial['level']?.toString() ?? '';
  late String state = widget.initial['state']?.toString() ?? '';
  late String category = widget.initial['category']?.toString() ?? '';
  late String income = widget.initial['income_band']?.toString() ?? '';
  late String gender = widget.initial['gender']?.toString() ?? '';
  late bool disability = widget.initial['disability'] == true;
  late bool consent = widget.consent;
  late final exams = TextEditingController(
    text: (widget.initial['exams'] is List) ? (widget.initial['exams'] as List).join(', ') : '',
  );

  static const levels = {
    'class9': 'Class 9',
    'class10': 'Class 10',
    'class11': 'Class 11',
    'class12': 'Class 12',
    'diploma': 'Diploma / Polytechnic',
    'ug': 'UG',
    'pg': 'PG',
    'phd': 'PhD',
  };
  static const incomes = {
    'lt1': 'Below ₹1 lakh',
    '1to2_5': '₹1 – 2.5 lakh',
    '2_5to5': '₹2.5 – 5 lakh',
    '5to8': '₹5 – 8 lakh',
    'gt8': 'Above ₹8 lakh',
  };

  @override
  void dispose() {
    exams.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final states = asMap(widget.meta['states']);
    final categories = stringList(widget.meta['categories'], limit: 20);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        _drop('Class / degree', level, levels.keys.toList(), (v) => setState(() => level = v), labels: levels),
        _drop('State', state, states.keys.map((e) => e.toString()).toList(), (v) => setState(() => state = v),
            labels: states.map((k, v) => MapEntry(k.toString(), v.toString()))),
        _drop('Category', category, categories, (v) => setState(() => category = v)),
        _drop('Family income', income, incomes.keys.toList(), (v) => setState(() => income = v), labels: incomes),
        _drop('Gender', gender, const ['female', 'male', 'other'], (v) => setState(() => gender = v)),
        TextField(controller: exams, decoration: const InputDecoration(labelText: 'Target exams')),
        SwitchListTile(
          contentPadding: EdgeInsets.zero,
          title: const Text('Person with disability'),
          value: disability,
          onChanged: (v) => setState(() => disability = v),
        ),
        CheckboxListTile(
          contentPadding: EdgeInsets.zero,
          value: consent,
          onChanged: (v) => setState(() => consent = v ?? false),
          title: Text(widget.meta['privacy']?.toString() ??
              'Save this profile on this device. It is sent only to compute matches.'),
        ),
        Row(
          children: [
            FilledButton(
              onPressed: () {
                if (!consent) {
                  ScaffoldMessenger.of(context).showSnackBar(
                    const SnackBar(content: Text('Tick consent to save the profile on this device.')),
                  );
                  return;
                }
                widget.onSave({
                  if (level.isNotEmpty) 'level': level,
                  if (state.isNotEmpty) 'state': state,
                  if (category.isNotEmpty) 'category': category,
                  if (income.isNotEmpty) 'income_band': income,
                  if (gender.isNotEmpty) 'gender': gender,
                  'disability': disability,
                  'exams': exams.text.split(',').map((s) => s.trim()).where((s) => s.isNotEmpty).toList(),
                }, consent);
              },
              child: const Text('Save profile'),
            ),
            const SizedBox(width: 8),
            TextButton(onPressed: widget.onDelete, child: const Text('Delete')),
          ],
        ),
      ],
    );
  }

  Widget _drop(String label, String value, List<String> options, ValueChanged<String> onChanged,
      {Map<String, String>? labels}) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: DropdownButtonFormField<String>(
        initialValue: options.contains(value) ? value : '',
        decoration: InputDecoration(labelText: label),
        items: [
          const DropdownMenuItem(value: '', child: Text('—')),
          for (final option in options)
            DropdownMenuItem(value: option, child: Text(labels?[option] ?? option)),
        ],
        onChanged: (v) => onChanged(v ?? ''),
      ),
    );
  }
}

class _Schemes extends StatelessWidget {
  const _Schemes({required this.rows, required this.loaded, required this.onLoad, this.disclaimer});
  final List<Map<String, dynamic>> rows;
  final bool loaded;
  final VoidCallback onLoad;
  final String? disclaimer;

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        FilledButton(onPressed: onLoad, child: const Text('Find scholarships')),
        const SizedBox(height: 12),
        if (loaded && rows.isEmpty) const Text('No matching schemes in the list yet.'),
        for (final row in rows) _SchemeCard(row: row),
        if (disclaimer != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(disclaimer!)),
      ],
    );
  }
}

class _SchemeCard extends StatelessWidget {
  const _SchemeCard({required this.row});
  final Map<String, dynamic> row;

  @override
  Widget build(BuildContext context) {
    return Card(
      margin: const EdgeInsets.only(bottom: 10),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(row['name']?.toString() ?? 'Scheme', style: Theme.of(context).textTheme.titleMedium),
            Text(row['status']?.toString() ?? ''),
            const SizedBox(height: 6),
            Text(row['summary']?.toString() ?? ''),
            Text('Amount: ${row['amount'] ?? '—'} · Deadline: ${row['deadline'] ?? '—'}'),
            if (row['portal'] != null)
              TextButton(onPressed: () => _open(row['portal'].toString()), child: const Text('Official portal')),
          ],
        ),
      ),
    );
  }
}

class _College extends StatefulWidget {
  const _College({required this.meta, required this.onPredict, this.result});
  final Map<String, dynamic> meta;
  final Map<String, dynamic>? result;
  final void Function(String rank, String category, String gender) onPredict;

  @override
  State<_College> createState() => _CollegeState();
}

class _CollegeState extends State<_College> {
  final rank = TextEditingController();
  String category = 'GEN';
  String gender = 'any';

  @override
  void dispose() {
    rank.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final data = widget.result;
    final rows = mapList(data?['results']);
    final categories = stringList(widget.meta['categories'], limit: 20);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('Uses official published closing ranks (${widget.meta['cutoff_rows'] ?? 0} rows).'),
        const SizedBox(height: 8),
        TextField(
          controller: rank,
          keyboardType: TextInputType.number,
          decoration: const InputDecoration(labelText: 'Your rank'),
        ),
        const SizedBox(height: 8),
        DropdownButtonFormField<String>(
          initialValue: categories.contains(category) ? category : (categories.isEmpty ? null : categories.first),
          decoration: const InputDecoration(labelText: 'Category'),
          items: [for (final item in categories) DropdownMenuItem(value: item, child: Text(item))],
          onChanged: (v) => setState(() => category = v ?? 'GEN'),
        ),
        const SizedBox(height: 8),
        FilledButton(
          onPressed: () => widget.onPredict(rank.text.trim(), category, gender),
          child: const Text('Predict colleges'),
        ),
        if (data?['note'] != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(data!['note'].toString())),
        if (data != null && rows.isEmpty && data['note'] == null)
          const Padding(padding: EdgeInsets.only(top: 8), child: Text('No colleges in the loaded data match this rank.')),
        for (final row in rows)
          ListTile(
            contentPadding: EdgeInsets.zero,
            title: Text(row['institute']?.toString() ?? ''),
            subtitle: Text(
              '${row['program'] ?? ''} · ${row['seat_type'] ?? ''} · closing ${row['closing_rank'] ?? ''}',
            ),
          ),
        if (data?['disclaimer'] != null) Text(data!['disclaimer'].toString()),
      ],
    );
  }
}

class _Plan extends StatefulWidget {
  const _Plan({required this.meta, required this.onBuild, this.result});
  final Map<String, dynamic> meta;
  final Map<String, dynamic>? result;
  final void Function(String date, String hours, String subjects) onBuild;

  @override
  State<_Plan> createState() => _PlanState();
}

class _PlanState extends State<_Plan> {
  final date = TextEditingController();
  final hours = TextEditingController(text: '4');
  final subjects = TextEditingController();

  @override
  void dispose() {
    date.dispose();
    hours.dispose();
    subjects.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final data = widget.result;
    final days = mapList(data?['plan']);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        TextField(
          controller: date,
          decoration: const InputDecoration(labelText: 'Exam date (YYYY-MM-DD)'),
        ),
        const SizedBox(height: 8),
        TextField(
          controller: hours,
          keyboardType: TextInputType.number,
          decoration: const InputDecoration(labelText: 'Hours per day'),
        ),
        const SizedBox(height: 8),
        TextField(
          controller: subjects,
          decoration: const InputDecoration(labelText: 'Subjects, comma separated'),
        ),
        const SizedBox(height: 8),
        FilledButton(
          onPressed: () => widget.onBuild(date.text.trim(), hours.text.trim(), subjects.text),
          child: const Text('Build my study plan'),
        ),
        if (data != null && data['error'] == null) ...[
          const SizedBox(height: 12),
          Text('${data['days'] ?? ''} days · ${data['total_hours'] ?? ''} hours'),
          for (final day in days.take(14))
            Text('${day['date'] ?? ''} · ${day['task'] ?? ''} (${day['hours'] ?? ''}h)'),
        ],
      ],
    );
  }
}

class _LinkCard extends StatelessWidget {
  const _LinkCard({required this.info});
  final Map<String, dynamic> info;

  @override
  Widget build(BuildContext context) {
    final items = mapList(info['items']);
    if (info.isEmpty) return const Text('Open the hub once the server is awake.');
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(info['title']?.toString() ?? '', style: Theme.of(context).textTheme.titleMedium),
        for (final item in items)
          ListTile(
            contentPadding: EdgeInsets.zero,
            title: Text(item['name']?.toString() ?? ''),
            trailing: const Icon(Icons.open_in_new_rounded),
            onTap: () => _open(item['url']?.toString() ?? ''),
          ),
        for (final tip in stringList(info['tips'])) Text('• $tip'),
      ],
    );
  }
}

Future<void> _open(String url) async {
  final uri = Uri.tryParse(url);
  if (uri == null) return;
  await launchUrl(uri, mode: LaunchMode.externalApplication);
}
