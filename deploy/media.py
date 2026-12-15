"""Create the web editions of the existing AIE1903 classroom and gameplay videos."""
from pathlib import Path
import argparse
import subprocess
from shutil import copyfile

SOURCES = Path(__file__).resolve().parents[1] / 'docs' / 'media'
CLIPS = {
    'class': 'classroom-pre/classroom-demo-light.mp4',
    'chronicle': 'lantern-chronicle-trailer.mp4',
    'court': 'matching-basketball.mp4',
    'matrix': 'noesis-matrix-demo.mp4',
    'original': 'lantern-road.mp4',
    'tools': 'chronicle-tool-journal.mp4',
}


def create_media(site, ffmpeg):
    out = site / 'media'
    out.mkdir(parents=True, exist_ok=True)
    for name, relative in CLIPS.items():
        source = SOURCES / relative
        if source.stat().st_size < 1024:
            raise RuntimeError(f'Run git lfs pull to retrieve {relative}.')
        dest = out / (name + '.mp4')
        if dest.exists() and dest.stat().st_mtime > source.stat().st_mtime:
            continue
        print('Preparing', name, flush=True)
        if name == 'court':
            copyfile(source, dest)
            continue
        temp = dest.with_suffix('.partial.mp4')
        subprocess.run([ffmpeg, '-hide_banner', '-loglevel', 'error', '-y', '-i', str(source),
                        '-map', '0:v:0', '-map', '0:a:0?', '-map_metadata', '-1',
                        '-vf', 'scale=min(1280\\,iw):-2:flags=lanczos,format=yuv420p',
                        '-c:v', 'libx264', '-crf', '22', '-preset', 'veryfast', '-threads', '6',
                        '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', str(temp)], check=True)
        temp.replace(dest)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out', type=Path, required=True)
    cli.add_argument('--ffmpeg', default='ffmpeg')
    args = cli.parse_args()
    create_media(args.out, args.ffmpeg)
