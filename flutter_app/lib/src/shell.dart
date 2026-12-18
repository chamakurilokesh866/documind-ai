import 'package:flutter/foundation.dart';
import 'package:material_ui/material_ui.dart';

import 'chat_page.dart';
import 'controller.dart';
import 'theme.dart';
import 'documents_page.dart';
import 'settings_page.dart';
import 'student_page.dart';
import 'studio_page.dart';
import 'tools_page.dart';
import 'voice_call_page.dart';
import 'widgets.dart';

class DocumindShell extends StatefulWidget {
  const DocumindShell({super.key, required this.controller});
  final AppController controller;

  @override
  State<DocumindShell> createState() => _DocumindShellState();
}

class _DocumindShellState extends State<DocumindShell> {
  final _scaffoldKey = GlobalKey<ScaffoldState>();
  int _lastToast = 0;

  AppController get c => widget.controller;

  @override
  void initState() {
    super.initState();
    c.addListener(_onChange);
    if (kIsWeb && Uri.base.queryParameters['call'] == 'speaking') {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted) return;
        Navigator.of(context).push(PageRouteBuilder<void>(
          pageBuilder: (context, animation, secondary) => VoiceCallPage(
            controller: c,
            autostart: false,
            previewState: 'Speaking',
          ),
        ));
      });
    }
  }

  @override
  void dispose() {
    c.removeListener(_onChange);
    super.dispose();
  }

  void _onChange() {
    if (!mounted) return;
    setState(() {});
    if (c.toastGen != _lastToast && c.toast != null) {
      _lastToast = c.toastGen;
      final message = c.toast!;
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (!mounted) return;
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(
      builder: (context, constraints) {
        final wide = constraints.maxWidth >= 900;
        final sidebar = _Sidebar(
          controller: c,
          onClose: wide ? null : () => _scaffoldKey.currentState?.closeDrawer(),
        );
        return Scaffold(
          key: _scaffoldKey,
          resizeToAvoidBottomInset: true,
          drawer: wide
              ? null
              : Drawer(
                  backgroundColor: Theme.of(context).brightness == Brightness.dark
                      ? DocumindTheme.sideDark
                      : DocumindTheme.sideLight,
                  child: SafeArea(child: sidebar),
                ),
          body: SafeArea(
            child: Column(
              children: [
                if (c.link == LinkState.waking || c.link == LinkState.offline)
                  LinkBanner(
                    message: c.linkError ??
                        'Documind is waking up. Free servers sleep when idle and can take a minute to come back.',
                    onRetry: c.refreshHealth,
                  ),
                Expanded(
                  child: Row(
                    children: [
                      if (wide)
                        SizedBox(
                          width: 260,
                          child: ColoredBox(
                            color: Theme.of(context).brightness == Brightness.dark
                                ? DocumindTheme.sideDark
                                : DocumindTheme.sideLight,
                            child: DecoratedBox(
                              decoration: BoxDecoration(
                                border: Border(
                                  right: BorderSide(color: Theme.of(context).colorScheme.outlineVariant),
                                ),
                              ),
                              child: sidebar,
                            ),
                          ),
                        ),
                      Expanded(child: _body(wide)),
                    ],
                  ),
                ),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _body(bool wide) {
    return Column(
      children: [
        if (!wide) _PhoneBar(controller: c, onMenu: () => _scaffoldKey.currentState?.openDrawer()),
        Expanded(
          child: IndexedStack(
            index: c.section.index,
            children: [
              ChatPage(controller: c),
              StudentPage(controller: c),
              StudioPage(controller: c),
              ToolsPage(controller: c),
              DocumentsPage(controller: c),
              SettingsPage(controller: c),
            ],
          ),
        ),
      ],
    );
  }
}

(String, String) _status(AppController controller) {
  final features = (controller.health?['features'] as Map?) ?? const {};
  if (controller.link == LinkState.checking) return ('Connecting', 'warn');
  if (controller.link == LinkState.waking) return ('Waking', 'warn');
  if (controller.link == LinkState.offline) return ('Offline', 'bad');
  if (features['ai_configured'] == true && features['last_ai_error'] == null) {
    return ('AI online', 'ok');
  }
  if (features['ai_configured'] == true) return ('AI busy', 'warn');
  return ('Source mode', 'warn');
}

class _PhoneBar extends StatelessWidget {
  const _PhoneBar({required this.controller, required this.onMenu});
  final AppController controller;
  final VoidCallback onMenu;

  @override
  Widget build(BuildContext context) {
    final chat = controller.section == AppSection.chat;
    return Padding(
      padding: const EdgeInsets.fromLTRB(4, 2, 4, 0),
      child: Row(
        children: [
          IconButton(
            key: const Key('menu-button'),
            tooltip: 'Menu',
            onPressed: onMenu,
            icon: const Icon(Icons.menu_rounded),
          ),
          if (chat)
            Expanded(
              child: Center(child: ModelMenu(controller: controller)),
            )
          else
            Expanded(
              child: Text(
                switch (controller.section) {
                  AppSection.student => 'Student Hub',
                  AppSection.studio => 'Studio',
                  AppSection.tools => 'Tools',
                  AppSection.documents => 'Documents',
                  AppSection.settings => 'Settings',
                  AppSection.chat => 'Documind',
                },
                style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 16),
              ),
            ),
          if (chat)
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

class _Sidebar extends StatelessWidget {
  const _Sidebar({required this.controller, this.onClose});
  final AppController controller;
  final VoidCallback? onClose;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final dark = theme.brightness == Brightness.dark;
    final status = _status(controller);
    return Material(
      color: dark ? DocumindTheme.sideDark : DocumindTheme.sideLight,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(12, 16, 12, 16),
        children: [
          Row(
            children: [
              const _Mark(),
              const SizedBox(width: 10),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('Documind', style: theme.textTheme.titleMedium),
                    Text(
                      controller.health?['version']?.toString() ?? 'AI',
                      style: theme.textTheme.bodySmall,
                    ),
                  ],
                ),
              ),
              IconButton(
                key: const Key('theme-toggle'),
                tooltip: 'Toggle theme',
                onPressed: () {
                  final next = theme.brightness == Brightness.dark ? ThemeMode.light : ThemeMode.dark;
                  controller.setTheme(next);
                },
                icon: Icon(theme.brightness == Brightness.dark
                    ? Icons.light_mode_rounded
                    : Icons.dark_mode_rounded),
              ),
            ],
          ),
          const SizedBox(height: 8),
          StatusPill(label: status.$1, kind: status.$2),
          const SizedBox(height: 10),
          LangMenu(controller: controller),
          const SizedBox(height: 12),
          TextButton.icon(
            key: const Key('new-chat'),
            style: TextButton.styleFrom(
              alignment: Alignment.centerLeft,
              foregroundColor: theme.colorScheme.onSurface,
              padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 12),
            ),
            onPressed: () {
              controller.newChat();
              onClose?.call();
            },
            icon: const Icon(Icons.add_rounded),
            label: const Text('New chat'),
          ),
          const SizedBox(height: 16),
          _NavTile(
            icon: Icons.chat_bubble_rounded,
            label: 'Chat',
            selected: controller.section == AppSection.chat,
            onTap: () => _go(AppSection.chat),
          ),
          _NavTile(
            key: const Key('nav-student'),
            icon: Icons.school_rounded,
            label: 'Student hub',
            selected: controller.section == AppSection.student,
            onTap: () => _go(AppSection.student),
          ),
          _NavTile(
            icon: Icons.draw_rounded,
            label: 'Studio',
            selected: controller.section == AppSection.studio,
            onTap: () => _go(AppSection.studio),
          ),
          _NavTile(
            icon: Icons.handyman_rounded,
            label: 'Tools',
            selected: controller.section == AppSection.tools,
            onTap: () => _go(AppSection.tools),
          ),
          _NavTile(
            icon: Icons.folder_rounded,
            label: 'Documents',
            selected: controller.section == AppSection.documents,
            onTap: () => _go(AppSection.documents),
          ),
          _NavTile(
            icon: Icons.settings_rounded,
            label: 'Settings',
            selected: controller.section == AppSection.settings,
            onTap: () => _go(AppSection.settings),
          ),
          const SizedBox(height: 18),
          Text('Chats', style: theme.textTheme.labelLarge),
          const SizedBox(height: 6),
          if (controller.chats.isEmpty)
            Text('Saved on this device', style: theme.textTheme.bodySmall)
          else
            for (final chat in controller.chats.take(30))
              ListTile(
                dense: true,
                contentPadding: const EdgeInsets.symmetric(horizontal: 8),
                shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
                selected: chat.id == controller.activeChatId && controller.section == AppSection.chat,
                title: Text(chat.title, maxLines: 1, overflow: TextOverflow.ellipsis),
                onTap: () {
                  controller.openChat(chat.id);
                  onClose?.call();
                },
                trailing: PopupMenuButton<String>(
                  tooltip: 'Chat actions',
                  onSelected: (value) async {
                    if (value == 'delete') {
                      await controller.deleteChat(chat.id);
                    } else if (value == 'rename') {
                      final title = await _rename(context, chat.title);
                      if (title != null) await controller.renameChat(chat.id, title);
                    }
                  },
                  itemBuilder: (context) => const [
                    PopupMenuItem(value: 'rename', child: Text('Rename')),
                    PopupMenuItem(value: 'delete', child: Text('Delete')),
                  ],
                ),
              ),
        ],
      ),
    );
  }

  void _go(AppSection section) {
    controller.open(section);
    onClose?.call();
  }

  Future<String?> _rename(BuildContext context, String current) {
    final text = TextEditingController(text: current);
    return showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Rename chat'),
        content: TextField(controller: text, autofocus: true, decoration: const InputDecoration(labelText: 'Title')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancel')),
          FilledButton(onPressed: () => Navigator.pop(context, text.text.trim()), child: const Text('Save')),
        ],
      ),
    );
  }
}

class _NavTile extends StatelessWidget {
  const _NavTile({
    super.key,
    required this.icon,
    required this.label,
    required this.selected,
    required this.onTap,
  });

  final IconData icon;
  final String label;
  final bool selected;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Padding(
      padding: const EdgeInsets.only(bottom: 4),
      child: ListTile(
        dense: true,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        selected: selected,
        selectedTileColor: scheme.brightness == Brightness.dark
            ? const Color(0xFF2F2F2F)
            : const Color(0xFFE8E8E8),
        leading: Icon(icon, size: 20),
        title: Text(label),
        onTap: onTap,
      ),
    );
  }
}

class _Mark extends StatelessWidget {
  const _Mark();

  @override
  Widget build(BuildContext context) {
    return Container(
      width: 36,
      height: 36,
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(10),
          border: Border.all(color: Theme.of(context).colorScheme.outlineVariant),
        ),
        child: Icon(Icons.auto_awesome_rounded, color: Theme.of(context).colorScheme.onSurface, size: 18),
    );
  }
}
