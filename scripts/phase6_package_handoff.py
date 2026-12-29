"""Verify frozen v4 and package its original files except pretrained, without altering it."""
import hashlib
import json
import zipfile
from pathlib import Path

from phase6_reconstruct_pretrained import SOURCES, digest


def main():
    root = Path('artifacts/phase6/candidate-bundle-v4')
    manifest_path = root / 'BUNDLE-MANIFEST.json'
    manifest = json.loads(manifest_path.read_text())
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    assert actual == set(manifest['files']) | {'BUNDLE-MANIFEST.json'}, 'Unmanifested or missing files'
    for name, expected in manifest['files'].items():
        assert digest(root / name) == expected, name
    output = Path('artifacts/phase6/handoff/final')
    output.mkdir(parents=True, exist_ok=True)
    archive = output / 'candidate-bundle-v4-without-pretrained.zip'
    if archive.exists():
        raise FileExistsError(archive)
    selected = sorted(name for name in actual if not name.startswith('pretrained/'))
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED) as zipped:
        for name in selected:
            zipped.write(root / name, f'candidate-bundle-v4/{name}')
        zipped.write('scripts/phase6_reconstruct_pretrained.py', 'phase6_reconstruct_pretrained.py')
    with zipfile.ZipFile(archive) as zipped:
        assert zipped.testzip() is None
        for name in selected:
            assert hashlib.sha256(zipped.read(f'candidate-bundle-v4/{name}')).hexdigest() == digest(root / name)
        assert not any('/pretrained/' in name for name in zipped.namelist())
    omitted = {name: {'sha256': checksum, 'repository': SOURCES[name.split('/')[1]][0],
                     'revision': SOURCES[name.split('/')[1]][1], 'bytes': (root / name).stat().st_size}
               for name, checksum in manifest['files'].items() if name.startswith('pretrained/')}
    receipt = dict(archive=str(archive.resolve()), archiveSha256=digest(archive),
        archiveBytes=archive.stat().st_size, originalManifestSha256=digest(manifest_path),
        verifiedOriginalFiles=len(manifest['files']), includedOriginalFiles=len(selected),
        omitted=omitted, sourceManifestHistoricalApproval='Preserved unchanged; current lead approval is in the handover')
    Path('docs/evaluation/phase6/bundle-v4-transfer.json').write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps({key: value for key, value in receipt.items() if key != 'omitted'}, indent=2))


if __name__ == '__main__':
    main()
