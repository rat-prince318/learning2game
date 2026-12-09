"""Package the official Kevin MacLeod recordings. Downloads resume at verified byte ranges.

python scripts/package_lantern_recordings.py --cache PATH
Requires requests, numpy, soundfile, and ffmpeg (or imageio-ffmpeg).
Use --verify to decode and inspect every shipped file without network access.
"""

import argparse
import concurrent.futures as futures
import hashlib
import io
import json
import math
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import quote

import numpy as np
import requests
import soundfile as sf

OUT = Path(__file__).resolve().parents[1] / "public/rpg/chronicle/music"
CATALOG = "https://incompetech.com/music/royalty-free/"
PART = 192 * 1024
MIRRORS = json.loads(
    Path(__file__)
    .with_name("lantern-recording-mirrors.json")
    .read_text(encoding="utf8")
)
CUES = """
title|Ishikari Lore|12|70
in1|Village Dawn|0|46
s72|Decline|8|62
s149|Court of the Queen|6|64
s207|Temple of the Manes|16|68
out1|Crossing the Divide|12|46
in2|Ripples|8|46
s287|Cattails|8|62
s408|Myst on the Moor|12|60
s423|Lord of the Land|10|58
out2|Teller of the Tales|12|48
in3|Heavy Interlude|8|48
s457|Firesong|14|59
s557|Thunder Dreams|12|60
out3|Floating Cities|16|48
in4|Guzheng City|6|48
s588|Suonatore di Liuto|2|58
s716|Folk Round|12|58
out4|Senbazuru|18|50
in5|Almost in F|6|46
s743|Comfortable Mystery|12|62
out5|Sovereign Quarter|6|50
in6|Frost Waltz|8|50
s888|The Snow Queen|17|64
s923|Thunderbird|18|60
out6|Finding Movement|6|48
in7|Village Consort|8|48
s1030|Thatched Villagers|8|58
s1061|Shenyang|7|72
s1086|Fluffing a Duck|9|48
s1142|The Britons|15|66
s1313|Eastern Thought|9|60
out7|Lost Frontier|20|54
in8|Crusade|6|48
s1472|Constancy Part One|16|70
s1524|Gloom Horizon|8|60
s1549|Dragon and Toast|13|72
s1586|Grave Matters|8|64
s1613|Wounded|8|58
s1708|Heartbreaking|5|60
s1781|Despair and Triumph|14|58
s1826|Dark Times|9|60
s1867|Dreams Become Real|18|60
s1935|Reunited|8|66
s1993|Lasting Hope|8|72
b-sword|Constancy Part Three|15|58
b-reef|Exotic Battle|10|64
b-ridge|Prelude and Action|12|62
b-mine|Stoneworld Battle|11|64
cart|The Descent|20|76
b-bracelet|Anguish|4|56
b-grove|Big Mojo|18|62
b-archive|Comfortable Mystery 3|10|56
b-snow|Constancy Part Two|14|64
b-riddle|Frost Waltz (Alternate)|8|58
b-patrol|Clash Defiant|17|70
b-dragon|Five Armies|16|72
b-dragon-2|Volatile Reaction|17|76
b-dragon-3|Black Vortex|14|80
""".strip()

_clients = threading.local()


def http():
    if not hasattr(_clients, "session"):
        _clients.session = requests.Session()
        _clients.session.headers["User-Agent"] = "EduGame-Music-Packager/1.0"
        _clients.session.headers["Accept-Encoding"] = "identity"
    return _clients.session


def byte_range(folder, url, index, total=None):
    start = index * PART
    end = min(start + PART, total or (start + PART)) - 1
    part = folder / f"{index:04d}.bin"
    size_path = folder / "length"
    if (
        part.exists()
        and size_path.exists()
        and part.stat().st_size == min(end + 1, int(size_path.read_text())) - start
    ):
        return part.read_bytes(), int(size_path.read_text())
    folder.mkdir(parents=True, exist_ok=True)
    for attempt in range(6):
        try:
            address = (
                url
                if attempt % 2
                else url.replace("//incompetech.com", "//www.incompetech.com")
            )
            with http().get(
                address,
                headers={"Range": f"bytes={start}-{end}"},
                timeout=(7, 16),
                stream=True,
            ) as response:
                response.raise_for_status()
                value = re.fullmatch(
                    r"bytes (\d+)-(\d+)/(\d+)",
                    response.headers.get("Content-Range", ""),
                )
                if not value or int(value[1]) != start:
                    raise IOError("Invalid range for " + address)
                extent = int(value[3])
                payload = bytearray()
                began = time.monotonic()
                for chunk in response.iter_content(16384):
                    payload.extend(chunk)
                    if time.monotonic() - began > 55:
                        raise TimeoutError("Slow range")
            if len(payload) != min(end + 1, extent) - start:
                raise IOError("Incomplete range")
            temp = part.with_suffix(".pending")
            temp.write_bytes(payload)
            temp.replace(part)
            if index == 0:
                size_path.write_text(str(extent))
            return bytes(payload), extent
        except (OSError, requests.RequestException):
            if attempt == 5:
                raise
            time.sleep(0.4 + attempt * 0.4)


def mirrored_recording(entry, cache):
    mirror = MIRRORS.get(entry["isrc"])
    if not mirror:
        return None
    if isinstance(mirror, dict):
        addresses = [mirror["url"]]
        length, digest = mirror["bytes"], mirror["sha256"]
        suffix = ".mp3"
    else:
        project, name, digest, length = mirror
        repo, commit = project.split("@")
        suffix = Path(name).suffix
        addresses = [
            "https://raw.githubusercontent.com/"
            + repo
            + "/"
            + commit
            + "/"
            + quote(name),
            "https://cdn.jsdelivr.net/gh/" + project + "/" + quote(name),
        ]
    target = cache / (entry["isrc"] + "-mirror" + suffix)

    def matches(data):
        if len(data) != length:
            return False
        if isinstance(mirror, dict):
            return hashlib.sha256(data).hexdigest() == digest
        return (
            hashlib.sha1(b"blob " + str(length).encode() + b"\0" + data).hexdigest()
            == digest
        )

    if target.exists() and matches(target.read_bytes()):
        return target
    for address in addresses:
        try:
            response = http().get(address, timeout=(8, 22))
            response.raise_for_status()
            data = response.content
            if not matches(data):
                raise IOError("Mirror digest mismatch")
            pending = target.with_suffix(".download")
            pending.write_bytes(data)
            pending.replace(target)
            return target
        except (OSError, requests.RequestException):
            continue
    return None


def get_excerpt(entry, cache, pool, start, take, length):
    original = cache / (entry["isrc"] + ".mp3")
    full = original if original.exists() else mirrored_recording(entry, cache)
    if full:
        with sf.SoundFile(full) as src:
            rate = src.samplerate
            if abs(len(src) / rate - length) < max(4, length * 0.035):
                src.seek(round(start * rate))
                pcm = src.read(round(take * rate), dtype="float32", always_2d=True)
                if len(pcm) >= rate * (take - 0.08):
                    return pcm, rate
    url = CATALOG + "mp3-royaltyfree/" + quote(entry["filename"])
    folder = cache / "ranges" / entry["isrc"]
    head, total = pool.submit(byte_range, folder, url, 0).result()
    # CBR and VBR sources share this path. When an initial estimate is short,
    # actual decoded sample count determines how many more packets to fetch.
    prefix = [head]
    estimate = min(total, round(total * (start + take + 2.5) / length * 1.09) + PART)
    while True:
        count = math.ceil(estimate / PART)
        parts = [
            pool.submit(byte_range, folder, url, i, total)
            for i in range(len(prefix), count)
        ]
        prefix.extend(job.result()[0] for job in parts)
        raw = b"".join(prefix)
        with sf.SoundFile(io.BytesIO(raw)) as src:
            rate = src.samplerate
            # Sequential decode avoids trusting a full-file VBR/Xing seek table for a prefix.
            pcm = src.read(
                round((start + take) * rate), dtype="float32", always_2d=True
            )[round(start * rate) :]
        if len(pcm) >= rate * (take - 0.08):
            return pcm, rate
        if estimate == total:
            raise ValueError("Truncated master: " + entry["title"])
        estimate = min(total, max(estimate + 3 * PART, int(estimate * 1.25)))


def ffmpeg_path():
    binary = shutil.which("ffmpeg")
    if binary:
        return binary
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def score_pcm(pcm, rate, bpm, end):
    # Integer bars make the pulse survive repeat boundaries. At the seam,
    # a short equal-power overlap rolls back into the same beat of the opening.
    beat = 60 / float(bpm) if bpm and float(bpm) > 0 else None
    overlap = (
        round(min(1.4, max(0.42, 2 * beat)) * rate) if beat else round(0.85 * rate)
    )
    bars = math.floor((len(pcm) - overlap) / (4 * beat * rate)) if beat else 0
    frames = round(bars * 4 * beat * rate) if bars else len(pcm) - overlap
    if frames < rate * 10:
        raise ValueError("Excerpt is too short: " + end)
    pcm = pcm[: frames + overlap]
    n = len(pcm) - frames
    weight = np.linspace(0, np.pi / 2, n, endpoint=True, dtype=np.float32)[:, None]
    seam = pcm[-n:] * np.cos(weight) + pcm[:n] * np.sin(weight)
    loop = np.concatenate([pcm[n:-n], seam], axis=0)
    # One constant gain leaves the level and sample slope continuous at the splice.
    rms = float(np.sqrt(np.mean(loop.astype("float64") ** 2)))
    peak = float(np.max(np.abs(loop)))
    if rms < 0.0001 or not np.isfinite(peak):
        raise ValueError("Silent or non-finite recording: " + end)
    return loop * min((10 ** (-18 / 20)) / rms, (10 ** (-1.7 / 20)) / peak)


def inspect_file(path, deep):
    with sf.SoundFile(path) as source:
        channels, rate, frames = source.channels, source.samplerate, len(source)
        if rate != 44100 or channels != 2 or frames < 10 * rate:
            raise ValueError("Invalid audio stream: " + str(path))
        if deep:
            pcm = source.read(dtype="float32", always_2d=True)
            if (
                len(pcm) != frames
                or not np.isfinite(pcm).all()
                or np.sqrt(np.mean(pcm**2)) < 0.015
            ):
                raise ValueError("Incomplete or silent track: " + str(path))
            # After gapless decode the endpoint separation should resemble a normal
            # adjacent-sample difference for this local signal, with encoder tolerance.
            edge = np.vstack((pcm[-2048:], pcm[:2048]))
            hop = float(np.max(np.abs(pcm[0] - pcm[-1])))
            limit = max(
                0.06, float(np.quantile(np.abs(np.diff(edge, axis=0)), 0.999)) * 2.5
            )
            if hop > limit:
                raise ValueError(
                    f"Discontinuous loop at {path.name} ({hop:.4f} vs {limit:.4f})"
                )
    return round(frames / rate, 3)


def build(spec, catalog, cache, network):
    cue, title, offset, requested = spec.split("|")
    entry = catalog[title]
    seconds = sum(int(n) * k for n, k in zip(entry["length"].split(":"), [3600, 60, 1]))
    start = min(float(offset), seconds * 0.18)
    take = min(float(requested), seconds - start - 0.45)
    target = OUT / (cue + ".mp3")
    # Keep source cache separate from the game. A marker associates earlier runs
    # with the exact packaging recipe so an interrupted build can be resumed.
    marker = cache / "pack-v3" / (cue + ".json")
    fingerprint = [entry["isrc"], offset, requested, entry.get("bpm")]
    if not (
        target.exists()
        and marker.exists()
        and json.loads(marker.read_text()) == fingerprint
    ):
        pcm, rate = get_excerpt(entry, cache, network, start, take, seconds)
        loop = score_pcm(pcm, rate, entry.get("bpm"), title)
        temp = target.with_suffix(".tmp.mp3")
        cmd = [
            ffmpeg_path(),
            "-nostdin",
            "-y",
            "-v",
            "error",
            "-f",
            "f32le",
            "-ar",
            str(rate),
            "-ac",
            str(loop.shape[1]),
            "-i",
            "pipe:0",
            "-map_metadata",
            "-1",
            "-ar",
            "44100",
            "-ac",
            "2",
            "-c:a",
            "libmp3lame",
            "-b:a",
            "96k",
            "-write_xing",
            "1",
            "-metadata",
            "artist=Kevin MacLeod",
            "-metadata",
            "title=" + title,
            str(temp),
        ]
        subprocess.run(cmd, input=loop.astype("<f4", copy=False).tobytes(), check=True)
        inspect_file(temp, True)
        temp.replace(target)
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text(json.dumps(fingerprint))
    return cue, {
        "title": title,
        "isrc": entry["isrc"],
        "seconds": inspect_file(target, False),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--connections", type=int, default=20)
    args = parser.parse_args()
    cues = CUES.splitlines()
    if args.verify:
        records = json.loads((OUT / "tracks.json").read_text(encoding="utf8"))
        if set(records) != {c.split("|")[0] for c in cues}:
            raise ValueError("Incomplete cue manifest")
        expected_titles = {spec.split("|")[0]: spec.split("|")[1] for spec in cues}
        if len({row["isrc"] for row in records.values()}) != len(records):
            raise ValueError("Multiple scenes share the same original recording")
        seen_audio = set()
        for cue, row in records.items():
            path = OUT / (cue + ".mp3")
            digest = hashlib.sha256(path.read_bytes()).digest()
            if row["title"] != expected_titles[cue] or digest in seen_audio:
                raise ValueError("Duplicate audio or incorrect title: " + cue)
            seen_audio.add(digest)
            actual = inspect_file(OUT / (cue + ".mp3"), True)
            if abs(actual - row["seconds"]) > 0.02:
                raise ValueError("Duration mismatch: " + cue)
        print(f"Decoded and checked all {len(records)} loops.")
        return
    if not args.cache:
        parser.error("--cache is required for packaging")
    cache = args.cache
    cache.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    index = cache / "pieces.json"
    if not index.exists():
        response = http().get(CATALOG + "pieces.json", timeout=(10, 30))
        response.raise_for_status()
        raw = response.content
        json.loads(raw)
        index.write_bytes(raw)
    catalog = {p["title"]: p for p in json.loads(index.read_text(encoding="utf8"))}
    result = {}
    priority = sorted(
        cues,
        key=lambda cue: not (cue.startswith(("title|", "b-dragon", "cart|", "s72|"))),
    )
    with (
        futures.ThreadPoolExecutor(max_workers=args.connections) as network,
        futures.ThreadPoolExecutor(max_workers=8) as workers,
    ):
        jobs = {
            workers.submit(build, cue, catalog, cache, network): cue for cue in priority
        }
        for job in futures.as_completed(jobs):
            cue, row = job.result()
            result[cue] = row
            print(f"{len(result)}/{len(cues)}  {cue}: {row['title']}", flush=True)
    ordered = {c.split("|")[0]: result[c.split("|")[0]] for c in cues}
    destination = OUT / "tracks.json"
    temp = destination.with_suffix(".tmp.json")
    temp.write_text(
        json.dumps(ordered, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    temp.replace(destination)


if __name__ == "__main__":
    main()
