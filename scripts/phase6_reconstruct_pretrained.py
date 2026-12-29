"""Reconstruct only omitted public weights, then verify the original frozen bundle.

Python 3.12. No third-party dependencies. No training or evaluation is performed.
Use --download to fetch missing files from exact publisher revisions.
"""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen


SOURCES = {
    'e5': ('intfloat/multilingual-e5-small', '614241f622f53c4eeff9890bdc4f31cfecc418b3'),
    'mobilenetv3': ('timm/mobilenetv3_small_100.lamb_in1k', '76b303ec28c466e9df37f4745dfb7aef20ab87ae'),
    'efficientnet-b0': ('timm/efficientnet_b0.ra_in1k', '1b5383e5f79cc0f7fc067e372f8f26a5fa73f26a'),
}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--download', action='store_true')
    args = parser.parse_args()
    root = args.bundle.resolve()
    manifest = json.loads((root / 'BUNDLE-MANIFEST.json').read_text())
    count = 0
    for name, expected in manifest['files'].items():
        target = (root / name).resolve()
        if not target.is_relative_to(root):
            raise ValueError('Invalid manifest path')
        if not target.exists() and name.startswith('pretrained/') and args.download:
            _, family, filename = name.split('/', 2)
            repo, revision = SOURCES[family]
            url = f'https://huggingface.co/{repo}/resolve/{revision}/{filename}'
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_suffix(target.suffix + '.partial')
            if temporary.exists():
                raise FileExistsError(f'Prior partial download requires inspection: {temporary}')
            try:
                with urlopen(url, timeout=120) as response, temporary.open('xb') as output:
                    while block := response.read(1024 * 1024):
                        output.write(block)
                if digest(temporary) != expected:
                    raise ValueError(f'Publisher bytes mismatch for {name}')
                temporary.replace(target)
            finally:
                temporary.unlink(missing_ok=True)
        if not target.exists() or digest(target) != expected:
            raise ValueError(f'Missing or mismatched frozen file: {name}')
        count += 1
    print(f'Original bundle verified: {count} files')


if __name__ == '__main__':
    main()
