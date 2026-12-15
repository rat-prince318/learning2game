"""Build the lazy PDF viewer assets without an external document service."""
from hashlib import sha256
from pathlib import Path
import tarfile
from urllib.request import urlopen

ARCHIVE = 'pdfjs-dist-6.5.438.tgz'
DIGEST = '7461aefcd27c4ef0dd76f9ca5760f09466eb6b3f934432670c12132e7b3d6faa'


def build_pdf(target: Path, cache: Path):
    cache.mkdir(parents=True, exist_ok=True)
    package = cache / ARCHIVE
    if not package.exists() or sha256(package.read_bytes()).hexdigest() != DIGEST:
        with urlopen('https://registry.npmjs.org/pdfjs-dist/-/' + ARCHIVE, timeout=60) as src:
            raw = src.read()
        if sha256(raw).hexdigest() != DIGEST:
            raise ValueError('PDF.js checksum mismatch')
        package.write_bytes(raw)
    names = {
        'legacy/build/pdf.min.mjs': 'pdf.mjs',
        'legacy/build/pdf.worker.min.mjs': 'pdf.worker.mjs',
        'LICENSE': 'LICENSE',
    }
    with tarfile.open(package, 'r:gz') as archive:
        for item in archive:
            name = item.name.removeprefix('package/')
            if not item.isfile() or '..' in Path(name).parts:
                continue
            if name not in names and not name.startswith(('standard_fonts/', 'cmaps/', 'wasm/', 'iccs/')):
                continue
            if 'quickjs' in name.lower():
                continue  # No embedded scripting or scripting sandbox.
            output = target / names.get(name, name)
            output.parent.mkdir(parents=True, exist_ok=True)
            data = archive.extractfile(item).read()
            if output.name.startswith('LICENSE'):
                data = b'\n'.join(line.rstrip() for line in data.splitlines()).rstrip() + b'\n'
            output.write_bytes(data)
