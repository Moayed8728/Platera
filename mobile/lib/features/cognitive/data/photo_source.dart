import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';

import 'photo_metadata.dart';

/// The customer or the device refused the camera or the photo library.
class PhotoDenied implements Exception {
  const PhotoDenied();
}

abstract interface class PhotoSource {
  /// Null when the customer closed the camera or gallery.
  Future<Uint8List?> take({required bool camera});
}

final photoSourceProvider = Provider<PhotoSource>(
  (_) => const DevicePhotoSource(),
);

/// Opens the system camera or gallery. Every temporary copy the picker made
/// is deleted once the photo is read, and details such as the place, time and
/// phone model are removed, so only the picture itself stays, in memory.
class DevicePhotoSource implements PhotoSource {
  const DevicePhotoSource();

  @override
  Future<Uint8List?> take({required bool camera}) async {
    final XFile? file;
    try {
      file = await ImagePicker().pickImage(
        source: camera ? ImageSource.camera : ImageSource.gallery,
        // Re-encoding keeps uploads small. It does not remove photo details.
        maxWidth: 1600,
        maxHeight: 1600,
        imageQuality: 85,
        requestFullMetadata: false,
      );
    } on PlatformException {
      throw const PhotoDenied();
    } on StateError {
      // This device has no camera support.
      throw const PhotoDenied();
    }
    if (file == null) return null;
    try {
      return withoutPhotoDetails(await file.readAsBytes());
    } finally {
      if (!kIsWeb) {
        await deletePickerCopies(File(file.path), sweep: Platform.isAndroid);
      }
    }
  }
}

/// On Android the picker copies a gallery photo to `<cache>/<uuid>/name`,
/// takes camera photos in `<cache>/<uuid>….jpg` and returns a third file,
/// `<cache>/scaled_name`. It deletes only some of them. [sweep] removes them
/// all, including any left behind when the app was closed in between.
Future<void> deletePickerCopies(File picked, {required bool sweep}) async {
  final uuid = RegExp(r'^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}');
  String name(FileSystemEntity entry) {
    final path = Platform.isWindows
        ? entry.path.replaceAll('/', Platform.pathSeparator)
        : entry.path;
    return path.split(Platform.pathSeparator).last;
  }

  Future<void> delete(FileSystemEntity entry) async {
    try {
      await entry.delete(recursive: true);
    } on FileSystemException {
      // Already gone, or the system owns it.
    }
  }

  await delete(picked);
  if (!sweep) return;
  final folder = picked.parent;
  final cache = uuid.hasMatch(name(folder)) ? folder.parent : folder;
  try {
    await for (final entry in cache.list(followLinks: false)) {
      if (uuid.hasMatch(name(entry)) || name(entry).startsWith('scaled_')) {
        await delete(entry);
      }
    }
  } on FileSystemException {
    // The system cleared the cache at the same time.
  }
}

const maxPhotoBytes = 5 * 1024 * 1024;

/// JPEG or PNG by content, or null. File names are not trusted.
String? photoType(Uint8List bytes) {
  bool starts(List<int> signature) =>
      bytes.length > signature.length &&
      [for (final (index, value) in signature.indexed) bytes[index] == value]
          .every((same) => same);
  if (starts(const [0xFF, 0xD8, 0xFF])) return 'image/jpeg';
  if (starts(const [0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A])) {
    return 'image/png';
  }
  return null;
}
