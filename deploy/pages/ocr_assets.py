"""Build the same-origin, LSTM-only Tesseract worker and two local dictionaries."""

from concurrent.futures import ThreadPoolExecutor
import gzip
from hashlib import sha256
from pathlib import Path
import tarfile
import time
from urllib.request import urlopen

_FAST = "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/"
_ASSETS = {
    "tesseract.js-6.0.1.tgz": (
        "https://registry.npmjs.org/tesseract.js/-/tesseract.js-6.0.1.tgz",
        "4a208f2560a527ea9fc339ba2fdf125c13bca6638c194a149379601a1418d0ed",
    ),
    "tesseract.js-core-6.1.2.tgz": (
        "https://registry.npmjs.org/tesseract.js-core/-/tesseract.js-core-6.1.2.tgz",
        "1b5863e7d912de9fc639222a38ede7876b2344565f8ad8d9527b242b0d793e24",
    ),
    "fast-chi_sim.traineddata": (
        _FAST + "chi_sim.traineddata",
        "a5fcb6f0db1e1d6d8522f39db4e848f05984669172e584e8d76b6b3141e1f730",
    ),
    "fast-eng.traineddata": (
        _FAST + "eng.traineddata",
        "7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2",
    ),
    "fast-LICENSE": (
        _FAST + "LICENSE",
        "cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30",
    ),
}


def build_ocr(target: Path, cache: Path) -> None:
    """Pin all downloads at build time. Only the packaged site serves runtime requests."""
    target.mkdir(parents=True, exist_ok=True)
    cache.mkdir(parents=True, exist_ok=True)

    def fetch(name: str) -> None:
        url, digest = _ASSETS[name]
        path = cache / name
        if path.is_file() and sha256(path.read_bytes()).hexdigest() == digest:
            return
        for attempt in range(4):
            try:
                with urlopen(url, timeout=75) as response:
                    data = response.read()
                if sha256(data).hexdigest() != digest:
                    raise ValueError(f"Checksum mismatch for {name}")
                path.write_bytes(data)
                return
            except OSError:
                if attempt == 3:
                    raise
                time.sleep(2**attempt)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch, _ASSETS))

    # The small worker protocol in course/ocr.js is pinned to Tesseract.js 6.0.1.
    # Its LSTM mode selects one of these two builds via SIMD feature detection.
    for package, members in (
        ("tesseract.js-6.0.1.tgz", {
            "dist/worker.min.js": "worker.min.js",
            "dist/worker.min.js.LICENSE.txt": "worker.min.js.LICENSE.txt",
            "LICENSE.md": "tesseract-js-LICENSE.txt",
        }),
        ("tesseract.js-core-6.1.2.tgz", {
            "tesseract-core-lstm.wasm.js": "tesseract-core-lstm.wasm.js",
            "tesseract-core-simd-lstm.wasm.js": "tesseract-core-simd-lstm.wasm.js",
            "LICENSE": "tesseract-core-LICENSE.txt",
        }),
    ):
        with tarfile.open(cache / package, "r:gz") as archive:
            for member, filename in members.items():
                with archive.extractfile("package/" + member) as source:
                    data = source.read()
                    if filename.endswith("LICENSE.txt"):
                        data = data.rstrip() + b"\n"
                    (target / filename).write_bytes(data)

    (target / "tessdata-fast-LICENSE.txt").write_bytes((cache / "fast-LICENSE").read_bytes())
    for lang in ("eng", "chi_sim"):
        data = (cache / f"fast-{lang}.traineddata").read_bytes()
        with gzip.GzipFile(target / f"{lang}.traineddata.gz", "wb", mtime=0) as output:
            output.write(data)
