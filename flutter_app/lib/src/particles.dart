import 'dart:math';

import 'package:material_ui/material_ui.dart';

/// Soft constellation behind the Documind wordmark. A few dozen dots,
/// redrawn once a frame, paused when animations are disabled.
class DocumindMark extends StatefulWidget {
  const DocumindMark({super.key});

  @override
  State<DocumindMark> createState() => _DocumindMarkState();
}

class _DocumindMarkState extends State<DocumindMark> with SingleTickerProviderStateMixin {
  late final AnimationController _clock = AnimationController(
    vsync: this,
    duration: const Duration(seconds: 8),
  )..repeat();
  late final List<_Dot> _dots = List.generate(42, (i) {
    final random = Random(i * 17 + 3);
    return _Dot(
      random.nextDouble(),
      random.nextDouble(),
      (random.nextDouble() - 0.5) * 0.08,
      (random.nextDouble() - 0.5) * 0.08,
      1.1 + random.nextDouble() * 1.3,
    );
  });

  @override
  void dispose() {
    _clock.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final reduce = MediaQuery.disableAnimationsOf(context);
    final dark = Theme.of(context).brightness == Brightness.dark;
    final ink = dark ? const Color(0xFFECECEC) : const Color(0xFF0D0D0D);
    return SizedBox(
      height: 132,
      width: 320,
      child: Stack(
        alignment: Alignment.bottomCenter,
        children: [
          Positioned.fill(
            child: AnimatedBuilder(
              animation: _clock,
              builder: (context, _) {
                return CustomPaint(
                  painter: _ParticlePainter(
                    dots: _dots,
                    t: reduce ? 0 : _clock.value,
                    ink: ink,
                  ),
                );
              },
            ),
          ),
          Padding(
            padding: const EdgeInsets.only(bottom: 6),
            child: Text(
              'Documind',
              style: Theme.of(context).textTheme.titleLarge?.copyWith(
                    letterSpacing: 2.4,
                    fontWeight: FontWeight.w600,
                  ),
            ),
          ),
        ],
      ),
    );
  }
}

class _Dot {
  _Dot(this.x, this.y, this.vx, this.vy, this.r);
  double x;
  double y;
  double vx;
  double vy;
  final double r;
}

class _ParticlePainter extends CustomPainter {
  _ParticlePainter({required this.dots, required this.t, required this.ink});
  final List<_Dot> dots;
  final double t;
  final Color ink;

  @override
  void paint(Canvas canvas, Size size) {
    final points = <Offset>[];
    for (final dot in dots) {
      var x = (dot.x + dot.vx * t) % 1;
      var y = (dot.y + dot.vy * t) % 1;
      if (x < 0) x += 1;
      if (y < 0) y += 1;
      points.add(Offset(x * size.width, y * size.height));
    }
    final line = Paint()
      ..strokeWidth = 1
      ..style = PaintingStyle.stroke;
    for (var i = 0; i < points.length; i++) {
      for (var j = i + 1; j < points.length; j++) {
        final dist = (points[i] - points[j]).distance;
        if (dist < 78) {
          line.color = ink.withValues(alpha: (1 - dist / 78) * 0.28);
          canvas.drawLine(points[i], points[j], line);
        }
      }
    }
    final fill = Paint()..color = ink.withValues(alpha: 0.85);
    for (var i = 0; i < points.length; i++) {
      canvas.drawCircle(points[i], dots[i].r, fill);
    }
  }

  @override
  bool shouldRepaint(_ParticlePainter old) => old.t != t || old.ink != ink;
}
