import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:platera/features/cognitive/data/photo_metadata.dart';
import 'package:platera/features/cognitive/data/photo_source.dart';

List<int> _segment(int marker, List<int> body) => [
  0xFF,
  marker,
  (body.length + 2) >> 8,
  (body.length + 2) & 0xFF,
  ...body,
];

/// Little-endian EXIF with a phone model and, optionally, a direction.
List<int> _exif(int? orientation) => _segment(0xE1, [
  ...ascii.encode('Exif'), 0, 0, //
  0x49, 0x49, 42, 0, 8, 0, 0, 0, //
  if (orientation == null) ...[
    0,
    0,
  ] else ...[
    1, 0, 0x12, 0x01, 3, 0, 1, 0, 0, 0, orientation, 0, 0, 0, //
  ],
  0, 0, 0, 0,
  ...ascii.encode('SECRET-PHONE-3.1390N'),
]);

Uint8List _jpeg({int? orientation}) => Uint8List.fromList([
  0xFF, 0xD8, //
  ..._segment(0xE0, [...ascii.encode('JFIF'), 0, 1, 1]),
  ..._exif(orientation),
  ..._segment(0xE2, [...ascii.encode('ICC_PROFILE'), 0, 7]),
  ..._segment(0xE2, ascii.encode('MPF SECRET')),
  ..._segment(0xED, ascii.encode('SECRET caption')),
  ..._segment(0xFE, ascii.encode('SECRET comment')),
  ..._segment(0xDB, [1, 2, 3]),
  ..._segment(0xDA, [4, 5]),
  9, 8, 0xFF, 0x00, 7, 0xFF, 0xD9, //
  ...ascii.encode('SECRET video'),
]);

String _text(Uint8List bytes) => latin1.decode(bytes);

void main() {
  test('a JPEG keeps its picture and direction but no details', () {
    final turned = withoutPhotoDetails(_jpeg(orientation: 6));
    expect(photoType(turned), 'image/jpeg');
    expect(_text(turned), isNot(contains('SECRET')));
    expect(_text(turned), contains('ICC_PROFILE'));
    expect(turned.sublist(turned.length - 7), [9, 8, 0xFF, 0, 7, 0xFF, 0xD9]);
    // The direction survives cleaning again, so it is written correctly.
    expect(withoutPhotoDetails(turned), turned);
    expect(_text(turned), contains('Exif'));
    expect(
      _text(withoutPhotoDetails(_jpeg(orientation: 1))),
      isNot(contains('Exif')),
    );
    expect(_text(withoutPhotoDetails(_jpeg())), isNot(contains('Exif')));
  });

  test('a PNG loses its text and time blocks', () {
    List<int> chunk(String type, List<int> body) => [
      0, 0, 0, body.length, ...ascii.encode(type), ...body, 1, 2, 3, 4, //
    ];
    final png = Uint8List.fromList([
      0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, //
      ...chunk('IHDR', [1]),
      ...chunk('tEXt', ascii.encode('SECRET')),
      ...chunk('eXIf', ascii.encode('SECRET')),
      ...chunk('IDAT', [5, 6]),
      ...chunk('IEND', []),
      ...ascii.encode('SECRET'),
    ]);
    final clean = withoutPhotoDetails(png);
    expect(photoType(clean), 'image/png');
    expect(_text(clean), isNot(contains('SECRET')));
    expect(_text(clean), contains('IDAT'));
  });

  test('a damaged or unknown file is refused, never sent as it is', () {
    final whole = _jpeg(orientation: 6);
    for (final bytes in [
      Uint8List.sublistView(whole, 0, 60),
      Uint8List.fromList([0xFF, 0xD8, 0xFF, 0xE1, 0, 0, 1]),
      Uint8List.fromList([0xFF, 0xD8, 1, 2, 3, 4]),
      Uint8List.fromList(ascii.encode('GIF89a SECRET')),
      Uint8List(0),
    ]) {
      expect(photoType(withoutPhotoDetails(bytes)), isNull);
    }
  });

  test('every copy the Android picker made is deleted', () async {
    const uuid = '123e4567-e89b-42d3-a456-426614174000';
    final cache = await Directory.systemTemp.createTemp('picker_test');
    addTearDown(() => cache.delete(recursive: true));
    Future<File> file(String path) =>
        File('${cache.path}/$path').create(recursive: true);
    final scaled = await file('scaled_photo.jpg');
    await file('$uuid/photo.jpg');
    await file('${uuid}4711.jpg');
    await file('scaled_older.jpg');
    final other = await file('other/keep.txt');

    await deletePickerCopies(scaled, sweep: true);
    final remaining = await cache.list().toList();
    expect(remaining, hasLength(1));
    expect(
      await FileSystemEntity.identical(
        remaining.single.path,
        other.parent.path,
      ),
      isTrue,
    );

    // A photo that wasn't resized is returned from its own folder.
    final original = await file('$uuid/photo.jpg');
    await deletePickerCopies(original, sweep: true);
    expect(await original.parent.exists(), isFalse);

    final elsewhere = await file('photo.jpg');
    await file('scaled_photo.jpg');
    await deletePickerCopies(elsewhere, sweep: false);
    expect(await elsewhere.exists(), isFalse);
    expect(await scaled.exists(), isTrue);
  });
}
