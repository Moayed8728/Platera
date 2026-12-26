import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../../core/theme/app_theme.dart';
import '../../../core/widgets/shared_widgets.dart';
import '../../marketplace/presentation/cart_widgets.dart';
import '../data/cognitive_models.dart';
import '../data/cognitive_providers.dart';
import '../data/cognitive_repository.dart';
import '../data/photo_source.dart';
import 'cognitive_widgets.dart';
import 'pantry_screen.dart';

/// Photo to pantry in explicit steps. A photo is sent only when the customer
/// asks, is held in memory only, and never saves anything by itself.
class CameraScreen extends ConsumerStatefulWidget {
  const CameraScreen({super.key});

  @override
  ConsumerState<CameraScreen> createState() => _CameraScreenState();
}

class _CameraScreenState extends ConsumerState<CameraScreen> {
  Uint8List? _photo;
  Recognition? _result;
  bool _busy = false;
  String? _problem;

  Future<void> _take({required bool camera}) async {
    setState(() => _problem = null);
    try {
      final photo = await ref.read(photoSourceProvider).take(camera: camera);
      if (photo == null || !mounted) return;
      setState(() {
        if (photoType(photo) == null) {
          _problem = 'Use a JPEG or PNG photo.';
        } else if (photo.length > maxPhotoBytes) {
          _problem = 'That photo is over 5 MB. Try another one.';
        } else {
          _photo = photo;
          _result = null;
        }
      });
    } on PhotoDenied {
      if (mounted) {
        setState(
          () => _problem = camera
              ? 'PLATERA can\'t use the camera. Allow it in your phone\'s '
                    'settings, choose a photo, or enter the ingredient '
                    'yourself.'
              : 'PLATERA can\'t open your photos. Allow it in your phone\'s '
                    'settings or enter the ingredient yourself.',
        );
      }
    }
  }

  Future<void> _identify() async {
    final photo = _photo;
    if (photo == null || _busy) return;
    setState(() {
      _busy = true;
      _problem = null;
    });
    try {
      final result = await ref
          .read(cognitiveRepositoryProvider)
          .recognize(photo, photoType(photo)!);
      // Ignore the answer if the customer moved on to another photo.
      if (mounted && identical(photo, _photo)) setState(() => _result = result);
    } on CognitiveFailure catch (failure) {
      if (!mounted) return;
      if (failure.code == 'RECOGNITION_UNAVAILABLE' ||
          failure.code == CognitiveFailure.notProvided) {
        ref.read(recognitionWithheldProvider.notifier).set(true);
        setState(() => _photo = null);
      } else {
        setState(() => _problem = cognitiveMessage(failure));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _discard() => setState(() {
    _photo = null;
    _result = null;
    _problem = null;
  });

  Future<void> _enter({Recognition? recognition}) async {
    final saved = await editPantry(context, recognition: recognition);
    if (!saved || !mounted) return;
    _discard();
    context.pushReplacement('/customer/meals/pantry');
  }

  @override
  Widget build(BuildContext context) {
    final withheld = ref.watch(recognitionWithheldProvider);
    return CognitivePage(
      title: 'Scan an ingredient',
      children: [
        SoftSwitcher(child: withheld ? _unavailable() : _scanner()),
        if (_problem != null) ...[
          const SizedBox(height: AppSpacing.small),
          NoticeCard(
            icon: Icons.no_photography_outlined,
            title: 'Photo not used',
            message: _problem!,
            error: true,
          ),
        ],
        const SizedBox(height: AppSpacing.regular),
        OutlinedButton.icon(
          onPressed: _busy ? null : _enter,
          icon: const Icon(Icons.edit_outlined),
          label: const Text('Enter it myself'),
        ),
        if (!withheld)
          const Padding(
            padding: EdgeInsets.only(top: AppSpacing.regular),
            child: Text(
              'Your photo is sent only when you tap Identify, and PLATERA '
              'doesn\'t keep it. A photo can\'t show how much you have or '
              'whether it\'s safe to eat.',
              textAlign: TextAlign.center,
            ),
          ),
      ],
    );
  }

  Widget _unavailable() => AccentPanel(
    key: const ValueKey('withheld'),
    icon: Icons.no_photography_outlined,
    title: 'Photo recognition is off',
    subtitle: 'PLATERA keeps it off until its accuracy test is accepted',
    child: Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        const Text(
          'Your photo wasn\'t used or saved. You can still add ingredients by '
          'name.',
          style: TextStyle(color: Colors.white),
        ),
        TextButton(
          style: TextButton.styleFrom(foregroundColor: lime),
          onPressed: () =>
              ref.read(recognitionWithheldProvider.notifier).set(false),
          child: const Text('Try the camera again'),
        ),
      ],
    ),
  );

  Widget _scanner() {
    final photo = _photo;
    final result = _result;
    return Column(
      key: const ValueKey('scanner'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _Viewfinder(photo: photo, scanning: _busy),
        const SizedBox(height: AppSpacing.regular),
        if (photo == null)
          Wrap(
            alignment: WrapAlignment.center,
            spacing: AppSpacing.small,
            children: [
              FilledButton.icon(
                onPressed: () => _take(camera: true),
                icon: const Icon(Icons.photo_camera),
                label: const Text('Take photo'),
              ),
              OutlinedButton.icon(
                onPressed: () => _take(camera: false),
                icon: const Icon(Icons.photo_library_outlined),
                label: const Text('Choose photo'),
              ),
            ],
          )
        else if (result == null)
          Wrap(
            alignment: WrapAlignment.center,
            spacing: AppSpacing.small,
            children: [
              FilledButton.icon(
                onPressed: _busy ? null : _identify,
                icon: const Icon(Icons.auto_awesome),
                label: Text(_busy ? 'Identifying…' : 'Identify'),
              ),
              TextButton(
                onPressed: _busy ? null : _discard,
                child: const Text('Discard photo'),
              ),
            ],
          )
        else
          _outcome(result),
      ],
    );
  }

  Widget _outcome(Recognition result) {
    final label = result.label;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.medium),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Semantics(
              liveRegion: true,
              child: Text(
                label == null
                    ? 'PLATERA doesn\'t recognise this'
                    : 'Is this ${label.toLowerCase()}?',
                style: Theme.of(context).textTheme.titleLarge,
              ),
            ),
            Text(
              label == null
                  ? 'Enter the ingredient yourself or try a clearer photo.'
                  : 'The model is ${(result.confidence * 100).round()}% '
                        'confident. It can be wrong, so you decide.',
            ),
            const SizedBox(height: AppSpacing.small),
            Wrap(
              spacing: AppSpacing.small,
              children: [
                if (label != null) ...[
                  FilledButton(
                    onPressed: () => _enter(recognition: result),
                    child: const Text('Yes, add amount'),
                  ),
                  TextButton(
                    onPressed: () => _enter(
                      recognition: Recognition(
                        id: result.id,
                        confidence: result.confidence,
                      ),
                    ),
                    child: const Text('No, choose another'),
                  ),
                ],
                TextButton(onPressed: _discard, child: const Text('New photo')),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

class _Viewfinder extends StatefulWidget {
  const _Viewfinder({required this.photo, required this.scanning});
  final Uint8List? photo;
  final bool scanning;

  @override
  State<_Viewfinder> createState() => _ViewfinderState();
}

class _ViewfinderState extends State<_Viewfinder>
    with SingleTickerProviderStateMixin {
  late final _sweep = AnimationController(
    vsync: this,
    duration: const Duration(milliseconds: 1400),
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _animate();
  }

  @override
  void didUpdateWidget(_Viewfinder old) {
    super.didUpdateWidget(old);
    _animate();
  }

  void _animate() {
    if (widget.scanning && !MediaQuery.disableAnimationsOf(context)) {
      if (!_sweep.isAnimating) _sweep.repeat(reverse: true);
    } else {
      _sweep.stop();
    }
  }

  @override
  void dispose() {
    _sweep.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Center(
    child: ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 420),
      child: AspectRatio(
        aspectRatio: 4 / 3,
        child: ClipRRect(
          borderRadius: BorderRadius.circular(18),
          child: Stack(
            fit: StackFit.expand,
            children: [
              ColoredBox(
                color: forest,
                child: widget.photo == null
                    ? const Icon(
                        Icons.center_focus_strong,
                        size: 72,
                        color: lime,
                      )
                    : Image.memory(
                        widget.photo!,
                        fit: BoxFit.cover,
                        semanticLabel: 'Your photo',
                        errorBuilder: (_, _, _) => const Center(
                          child: Text(
                            'This photo can\'t be shown',
                            style: TextStyle(color: Colors.white),
                          ),
                        ),
                      ),
              ),
              if (widget.scanning) ...[
                AnimatedBuilder(
                  animation: _sweep,
                  builder: (_, _) => Align(
                    alignment: Alignment(0, _sweep.value * 2 - 1),
                    child: Container(height: 3, color: lime),
                  ),
                ),
                const Align(
                  alignment: Alignment.bottomCenter,
                  child: LoadingState(label: 'Identifying your photo'),
                ),
              ],
            ],
          ),
        ),
      ),
    ),
  );
}
