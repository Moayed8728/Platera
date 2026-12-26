import 'dart:typed_data';

/// The same picture without the details a phone stores beside it: place,
/// time, phone model, thumbnails and comments. Only the direction a JPEG must
/// be turned is kept, so photos don't arrive sideways. Anything that isn't a
/// readable JPEG or PNG becomes empty and is refused later, never sent as is.
Uint8List withoutPhotoDetails(Uint8List bytes) {
  try {
    if (bytes.length > 3 && bytes[0] == 0xFF && bytes[1] == 0xD8) {
      return _jpeg(bytes);
    }
    if (bytes.length > 8 && bytes[0] == 0x89 && bytes[1] == 0x50) {
      return _png(bytes);
    }
  } on RangeError {
    // Cut off or damaged.
  }
  return Uint8List(0);
}

Uint8List _jpeg(Uint8List bytes) {
  final data = ByteData.sublistView(bytes);
  final kept = BytesBuilder();
  int? orientation;
  var at = 2;
  while (true) {
    if (bytes[at] != 0xFF) return Uint8List(0);
    final marker = bytes[at + 1];
    // Padding before a marker.
    if (marker == 0xFF) {
      at++;
      continue;
    }
    final length = data.getUint16(at + 2);
    if (length < 2) return Uint8List(0);
    final end = at + 2 + length;
    final segment = Uint8List.sublistView(bytes, at, end);
    if (marker == 0xE1) orientation ??= _orientation(segment);
    // Of the extra blocks only the basic header and the colour data stay:
    // they change how the picture looks. Others hold details or previews.
    final details =
        marker == 0xFE ||
        (marker >= 0xE0 &&
            marker <= 0xEF &&
            marker != 0xEE &&
            !_named(segment, marker == 0xE0 ? 'JFIF' : 'ICC_PROFILE'));
    if (!details) kept.add(segment);
    at = end;
    // The picture itself starts here. Later markers belong to its coding.
    if (marker == 0xDA) break;
  }
  final finish = _jpegEnd(bytes, at);
  return (BytesBuilder()
        ..add(const [0xFF, 0xD8])
        ..add(orientation == null ? const [] : _turn(orientation))
        ..add(kept.takeBytes())
        ..add(Uint8List.sublistView(bytes, at, finish)))
      .takeBytes();
}

/// Phones append previews, depth maps and video after the picture ends.
int _jpegEnd(Uint8List bytes, int from) {
  for (var at = from; at < bytes.length - 1; at++) {
    if (bytes[at] == 0xFF && bytes[at + 1] == 0xD9) return at + 2;
  }
  return bytes.length;
}

bool _named(Uint8List segment, String name) =>
    segment.length >= 4 + name.length &&
    String.fromCharCodes(segment, 4, 4 + name.length) == name;

/// The EXIF orientation (2 to 8), or null when it is absent or upright.
int? _orientation(Uint8List segment) {
  const tiff = 10;
  if (segment.length < tiff + 8 || !_named(segment, 'Exif')) return null;
  final data = ByteData.sublistView(segment, tiff);
  final endian = data.getUint8(0) == 0x49 ? Endian.little : Endian.big;
  final table = data.getUint32(4, endian);
  if (table + 2 > data.lengthInBytes) return null;
  final count = data.getUint16(table, endian);
  for (var row = 0; row < count; row++) {
    final at = table + 2 + row * 12;
    if (at + 12 > data.lengthInBytes) return null;
    if (data.getUint16(at, endian) == 0x0112) {
      final value = data.getUint16(at + 8, endian);
      return value >= 2 && value <= 8 ? value : null;
    }
  }
  return null;
}

/// An EXIF block that holds nothing but the orientation.
List<int> _turn(int orientation) => [
  0xFF, 0xE1, 0, 34, //
  0x45, 0x78, 0x69, 0x66, 0, 0, // "Exif"
  0x4D, 0x4D, 0, 42, 0, 0, 0, 8, // big-endian, table at 8
  0, 1, 0x01, 0x12, 0, 3, 0, 0, 0, 1, 0, orientation, 0, 0, //
  0, 0, 0, 0,
];

Uint8List _png(Uint8List bytes) {
  final data = ByteData.sublistView(bytes);
  final kept = BytesBuilder()..add(Uint8List.sublistView(bytes, 0, 8));
  var at = 8;
  while (true) {
    final end = at + 12 + data.getUint32(at);
    final type = String.fromCharCodes(bytes, at + 4, at + 8);
    if (!const {'tEXt', 'zTXt', 'iTXt', 'eXIf', 'tIME'}.contains(type)) {
      kept.add(Uint8List.sublistView(bytes, at, end));
    }
    // Nothing after the end marker belongs to the picture.
    if (type == 'IEND') return kept.takeBytes();
    at = end;
  }
}
