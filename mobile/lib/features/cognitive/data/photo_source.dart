import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';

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

/// Opens the system camera or gallery. The picker's temporary copy is deleted
/// as soon as it is read, so the photo then exists only in memory.
class DevicePhotoSource implements PhotoSource {
  const DevicePhotoSource();

  @override
  Future<Uint8List?> take({required bool camera}) async {
    final XFile? file;
    try {
      file = await ImagePicker().pickImage(
        source: camera ? ImageSource.camera : ImageSource.gallery,
        // Re-encoding keeps uploads small; no location data is requested.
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
      return await file.readAsBytes();
    } finally {
      if (!kIsWeb) {
        try {
          await File(file.path).delete();
        } on FileSystemException {
          // Already gone, or the system owns it.
        }
      }
    }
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
