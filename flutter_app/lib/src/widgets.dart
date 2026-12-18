import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:material_ui/material_ui.dart';

class Appear extends StatefulWidget {
  const Appear({super.key, required this.child});
  final Widget child;

  @override
  State<Appear> createState() => _AppearState();
}

class _AppearState extends State<Appear> with SingleTickerProviderStateMixin {
  late final AnimationController _controller = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 280),
  );

  @override
  void initState() {
    super.initState();
    _controller.forward();
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final curved = CurvedAnimation(parent: _controller, curve: Curves.easeOutCubic);
    return FadeTransition(
      opacity: curved,
      child: SlideTransition(
        position: Tween<Offset>(begin: const Offset(0, 0.04), end: Offset.zero).animate(curved),
        child: widget.child,
      ),
    );
  }
}

class TypingDots extends StatefulWidget {
  const TypingDots({super.key, this.label = 'Writing'});
  final String label;

  @override
  State<TypingDots> createState() => _TypingDotsState();
}

class _TypingDotsState extends State<TypingDots> with SingleTickerProviderStateMixin {
  late final AnimationController _controller = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 900),
  )..repeat();

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final color = Theme.of(context).colorScheme.primary;
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(widget.label, style: Theme.of(context).textTheme.bodyMedium),
        const SizedBox(width: 8),
        AnimatedBuilder(
          animation: _controller,
          builder: (context, _) {
            return Row(
              mainAxisSize: MainAxisSize.min,
              children: List.generate(3, (i) {
                final t = (_controller.value + i * 0.18) % 1;
                final scale = 0.55 + (t < 0.5 ? t : 1 - t) * 0.9;
                return Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 2),
                  child: Transform.scale(
                    scale: scale,
                    child: Container(
                      width: 7,
                      height: 7,
                      decoration: BoxDecoration(color: color, shape: BoxShape.circle),
                    ),
                  ),
                );
              }),
            );
          },
        ),
      ],
    );
  }
}

/// Image placeholder that eases toward 95% and jumps to 100% when
/// [complete] becomes true, matching the web UI.
class ImageProgress extends StatefulWidget {
  const ImageProgress({
    super.key,
    this.serverPercent,
    this.complete = false,
    this.onFinished,
  });

  final double? serverPercent;
  final bool complete;
  final VoidCallback? onFinished;

  @override
  State<ImageProgress> createState() => _ImageProgressState();
}

class _ImageProgressState extends State<ImageProgress> {
  static const _expectedMs = 15000.0;
  final _started = DateTime.now();
  Timer? _timer;
  double _shown = 2;
  bool _finished = false;

  @override
  void initState() {
    super.initState();
    _timer = Timer.periodic(const Duration(milliseconds: 80), (_) => _tick());
    _tick();
  }

  @override
  void didUpdateWidget(ImageProgress oldWidget) {
    super.didUpdateWidget(oldWidget);
    _tick();
  }

  void _tick() {
    if (!mounted) return;
    final elapsed = DateTime.now().difference(_started).inMilliseconds;
    final eased = 95 * (1 - _exp(-elapsed / (_expectedMs / 2.5)));
    var next = eased;
    final server = widget.serverPercent;
    if (server != null && server < 100) {
      next = next < server ? server.clamp(0, 95) : next;
      if (next > 95 && !widget.complete) next = 95;
    }
    if (widget.complete) next = 100;
    if ((next - _shown).abs() < 0.2 && !widget.complete) return;
    setState(() => _shown = next.clamp(0, 100));
    if (widget.complete && !_finished) {
      _finished = true;
      _timer?.cancel();
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) widget.onFinished?.call();
      });
    }
  }

  double _exp(double x) {
    // e^(-x) for a small positive x, without dart:math import noise in tests.
    var result = 1.0;
    var term = 1.0;
    final y = -x;
    for (var n = 1; n < 20; n++) {
      term *= y / n;
      result += term;
    }
    return result;
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final pct = _shown.round();
    return Semantics(
      label: 'Generating image',
      value: '$pct percent',
      child: Container(
        key: const Key('image-progress'),
        margin: const EdgeInsets.only(top: 8),
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(
          borderRadius: BorderRadius.circular(16),
          color: theme.colorScheme.secondaryContainer.withValues(alpha: 0.55),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            AspectRatio(
              aspectRatio: 16 / 9,
              child: DecoratedBox(
                decoration: BoxDecoration(
                  borderRadius: BorderRadius.circular(12),
                  gradient: LinearGradient(
                    begin: Alignment.topLeft,
                    end: Alignment.bottomRight,
                    colors: [
                      theme.colorScheme.primary.withValues(alpha: 0.18),
                      theme.colorScheme.secondary.withValues(alpha: 0.28),
                    ],
                  ),
                ),
                child: Icon(Icons.image_outlined, size: 42, color: theme.colorScheme.primary),
              ),
            ),
            const SizedBox(height: 10),
            ClipRRect(
              borderRadius: BorderRadius.circular(99),
              child: LinearProgressIndicator(
                value: _shown / 100,
                minHeight: 8,
                backgroundColor: theme.colorScheme.surface.withValues(alpha: 0.7),
              ),
            ),
            const SizedBox(height: 8),
            Text(
              pct >= 100 ? 'Done · 100%' : 'Creating your image… $pct%',
              key: const Key('image-progress-label'),
              style: theme.textTheme.labelLarge,
            ),
          ],
        ),
      ),
    );
  }
}

Uint8List? bytesFromImageUrl(String url) {
  if (!url.startsWith('data:')) return null;
  final comma = url.indexOf(',');
  if (comma < 0 || comma == url.length - 1) return null;
  try {
    return base64Decode(url.substring(comma + 1));
  } on FormatException {
    return null;
  }
}

class ChatImage extends StatelessWidget {
  const ChatImage({super.key, required this.url, this.caption, this.heroTag});

  final String url;
  final String? caption;
  final String? heroTag;

  @override
  Widget build(BuildContext context) {
    final image = _image(url);
    final framed = ClipRRect(
      borderRadius: BorderRadius.circular(16),
      child: image,
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        GestureDetector(
          onTap: () {
            Navigator.of(context).push(_ImageRoute(url: url, caption: caption, heroTag: heroTag));
          },
          child: heroTag == null ? framed : Hero(tag: heroTag!, child: framed),
        ),
        if (caption != null && caption!.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 6),
            child: Text(caption!, style: Theme.of(context).textTheme.bodySmall),
          ),
      ],
    );
  }

  Widget _image(String url) {
    final bytes = bytesFromImageUrl(url);
    if (bytes != null) {
      return Image.memory(bytes, fit: BoxFit.cover, gaplessPlayback: true);
    }
    return Image.network(
      url,
      fit: BoxFit.cover,
      errorBuilder: (context, error, stack) => const SizedBox(
        height: 120,
        child: Center(child: Text('Image could not be loaded')),
      ),
    );
  }
}

class _ImageRoute extends PageRouteBuilder<void> {
  _ImageRoute({required this.url, this.caption, this.heroTag})
      : super(
          transitionDuration: const Duration(milliseconds: 280),
          reverseTransitionDuration: const Duration(milliseconds: 200),
          pageBuilder: (context, animation, secondary) {
            return _ImageViewer(url: url, caption: caption, heroTag: heroTag);
          },
          transitionsBuilder: (context, animation, secondary, child) {
            final curved = CurvedAnimation(parent: animation, curve: Curves.easeOutCubic);
            return FadeTransition(
              opacity: curved,
              child: ScaleTransition(
                scale: Tween<double>(begin: 0.96, end: 1).animate(curved),
                child: child,
              ),
            );
          },
        );

  final String url;
  final String? caption;
  final String? heroTag;
}

class _ImageViewer extends StatelessWidget {
  const _ImageViewer({required this.url, this.caption, this.heroTag});
  final String url;
  final String? caption;
  final String? heroTag;

  @override
  Widget build(BuildContext context) {
    final bytes = bytesFromImageUrl(url);
    final image = bytes != null
        ? Image.memory(bytes, fit: BoxFit.contain)
        : Image.network(url, fit: BoxFit.contain);
    return Scaffold(
      backgroundColor: Colors.black,
      appBar: AppBar(
        backgroundColor: Colors.black,
        foregroundColor: Colors.white,
        title: Text(caption ?? 'Image', maxLines: 1, overflow: TextOverflow.ellipsis),
      ),
      body: SafeArea(
        child: Center(
          child: InteractiveViewer(
            minScale: 0.8,
            maxScale: 4,
            child: heroTag == null ? image : Hero(tag: heroTag!, child: image),
          ),
        ),
      ),
    );
  }
}

class StatusPill extends StatelessWidget {
  const StatusPill({super.key, required this.label, required this.kind});

  final String label;
  final String kind;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final color = switch (kind) {
      'ok' => const Color(0xFF10A37F),
      'warn' => scheme.onSurfaceVariant,
      _ => scheme.error,
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(99),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Container(width: 8, height: 8, decoration: BoxDecoration(color: color, shape: BoxShape.circle)),
          const SizedBox(width: 6),
          Text(label, style: Theme.of(context).textTheme.labelMedium?.copyWith(color: color)),
        ],
      ),
    );
  }
}

class LinkBanner extends StatelessWidget {
  const LinkBanner({super.key, required this.message, required this.onRetry});
  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Material(
      color: scheme.secondaryContainer,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(16, 10, 8, 10),
        child: Row(
          children: [
            Icon(Icons.hourglass_top_rounded, color: scheme.onSecondaryContainer),
            const SizedBox(width: 10),
            Expanded(
              child: Text(message, style: TextStyle(color: scheme.onSecondaryContainer)),
            ),
            TextButton(onPressed: onRetry, child: const Text('Retry')),
          ],
        ),
      ),
    );
  }
}
