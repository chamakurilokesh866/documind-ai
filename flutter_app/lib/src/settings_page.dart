import 'package:material_ui/material_ui.dart';

import 'client.dart';
import 'controller.dart';

class SettingsPage extends StatefulWidget {
  const SettingsPage({super.key, required this.controller});
  final AppController controller;

  @override
  State<SettingsPage> createState() => _SettingsPageState();
}

class _SettingsPageState extends State<SettingsPage> {
  late final _base = TextEditingController(text: widget.controller.baseUrl);
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _name = TextEditingController();
  final _memory = TextEditingController();
  bool _signup = false;
  List<Map<String, dynamic>> _memories = [];

  AppController get c => widget.controller;

  @override
  void dispose() {
    _base.dispose();
    _email.dispose();
    _password.dispose();
    _name.dispose();
    _memory.dispose();
    super.dispose();
  }

  Future<void> _loadMemories() async {
    try {
      final rows = await c.memories();
      if (mounted) setState(() => _memories = rows);
    } on ApiException catch (error) {
      c.showToast(error.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final user = c.user;
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 12, 16, 28),
      children: [
        Text('Settings', style: Theme.of(context).textTheme.headlineMedium),
        const SizedBox(height: 12),
        Text('Appearance', style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        SegmentedButton<ThemeMode>(
          segments: const [
            ButtonSegment(value: ThemeMode.system, label: Text('System')),
            ButtonSegment(value: ThemeMode.light, label: Text('Light')),
            ButtonSegment(value: ThemeMode.dark, label: Text('Dark')),
          ],
          selected: {c.themeMode},
          onSelectionChanged: (value) => c.setTheme(value.first),
        ),
        const SizedBox(height: 20),
        Text('Server', style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        TextField(
          controller: _base,
          decoration: const InputDecoration(
            labelText: 'Backend URL',
            helperText: 'Defaults to the Render deployment. Change it for a local server.',
          ),
        ),
        const SizedBox(height: 8),
        FilledButton.tonal(
          onPressed: () => c.setBaseUrl(_base.text),
          child: const Text('Save and reconnect'),
        ),
        const SizedBox(height: 8),
        SwitchListTile(
          contentPadding: EdgeInsets.zero,
          title: const Text('Show related pictures'),
          value: c.showImages,
          onChanged: (v) => c.updatePrefs(images: v),
        ),
        SwitchListTile(
          contentPadding: EdgeInsets.zero,
          title: const Text('Privacy mode'),
          subtitle: const Text('Don’t save this chat on the server, even if you are signed in.'),
          value: c.privacy,
          onChanged: (v) => c.updatePrefs(privacyMode: v),
        ),
        SwitchListTile(
          contentPadding: EdgeInsets.zero,
          title: const Text('Help Documind learn'),
          subtitle: const Text(
            'With consent, questions and feedback are stored after phone numbers, emails and IDs are removed. Nothing trains a model without review.',
          ),
          value: c.learnConsent,
          onChanged: (v) => c.updatePrefs(learn: v),
        ),
        Text('Sources to read: ${c.topK}'),
        Slider(
          value: c.topK.toDouble(),
          min: 1,
          max: 10,
          divisions: 9,
          label: '${c.topK}',
          onChanged: (v) => c.updatePrefs(top: v.round()),
        ),
        const SizedBox(height: 12),
        Text('Account', style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 8),
        if (user != null) ...[
          Text(user['email']?.toString() ?? user['name']?.toString() ?? 'Signed in'),
          TextButton(onPressed: c.signOut, child: const Text('Sign out')),
          const SizedBox(height: 8),
          Text('Memory', style: Theme.of(context).textTheme.titleMedium),
          TextField(
            controller: _memory,
            decoration: const InputDecoration(labelText: 'Remember that…'),
          ),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            children: [
              FilledButton.tonal(
                onPressed: () async {
                  await c.addMemory(_memory.text.trim());
                  _memory.clear();
                  await _loadMemories();
                },
                child: const Text('Save memory'),
              ),
              OutlinedButton(onPressed: _loadMemories, child: const Text('Refresh')),
            ],
          ),
          for (final memory in _memories)
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(memory['text']?.toString() ?? ''),
              trailing: IconButton(
                tooltip: 'Delete memory',
                onPressed: () async {
                  await c.deleteMemory(memory['id'].toString());
                  await _loadMemories();
                },
                icon: const Icon(Icons.delete_outline_rounded),
              ),
            ),
        ] else ...[
          if (_signup)
            TextField(controller: _name, decoration: const InputDecoration(labelText: 'Name')),
          TextField(
            controller: _email,
            keyboardType: TextInputType.emailAddress,
            decoration: const InputDecoration(labelText: 'Email'),
          ),
          const SizedBox(height: 8),
          TextField(
            controller: _password,
            obscureText: true,
            decoration: const InputDecoration(labelText: 'Password'),
          ),
          const SizedBox(height: 8),
          FilledButton(
            onPressed: () => c.signIn(
              signup: _signup,
              email: _email.text,
              password: _password.text,
              name: _name.text,
            ),
            child: Text(_signup ? 'Create account' : 'Sign in'),
          ),
          TextButton(
            onPressed: () => setState(() => _signup = !_signup),
            child: Text(_signup ? 'I already have an account' : 'Create an account'),
          ),
        ],
        const SizedBox(height: 16),
        Text(
          'Chats are saved on this device. The web app cannot be called from another website because the server does not send CORS headers — mobile, desktop and a same-origin web build can.',
          style: Theme.of(context).textTheme.bodySmall,
        ),
      ],
    );
  }
}
