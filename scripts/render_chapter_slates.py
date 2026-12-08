"""Rasterize the eight Chinese chapter slates using the two fonts on the artist's PC.

Run from any working directory with Pillow, Node.js and the licensed local fonts.
Only finished illustrations and their dimensions are used by the web game.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "public/rpg/chronicle/stage-art/slates"
KAI = Path("C:/Windows/Fonts/STKAITI.TTF")
LI = Path("C:/Windows/Fonts/STLITI.TTF")
TITLE_PX = 176
BODY_PX = 56
LABEL_PX = 58
PADDING = 8
NUMERALS = "一二三四五六七八"


def opening_sentences():
    program = """
    import fs from 'node:fs';
    import {parseStory, displayTitle} from './public/rpg/chronicle/script.js';
    const chapters = parseStory(fs.readFileSync('public/rpg/chronicle/script.zh.md','utf8'));
    const items = chapters.map(c => {
      const opening = c.events.find(e => e.kind === 'line' && e.section === 'opening');
      return [displayTitle(c.title), opening.text.match(/^.*?[。！？]/u)[0]];
    });
    process.stdout.write(JSON.stringify(items));
    """
    raw = subprocess.check_output(["node", "--input-type=module", "-e", program], cwd=ROOT)
    return json.loads(raw.decode("utf8"))


def glyphs(text, font, color):
    left, top, right, bottom = font.getbbox(text)
    img = Image.new("RGBA", (right - left, bottom - top))
    ImageDraw.Draw(img).text((-left, -top), text, fill=color, font=font)
    return img.crop(img.getbbox())


def heading(number, title, font, small):
    label = glyphs("第" + NUMERALS[number - 1] + "章", small, "#d7bd87")
    name = glyphs(title, font, "#f5ebd7")
    width = max(label.width, name.width) + 2 * PADDING
    gap = round(TITLE_PX * .28)
    image = Image.new("RGBA", (width, 2 * PADDING + label.height + gap + name.height))
    image.paste(label, ((width - label.width) // 2, PADDING))
    image.paste(name, ((width - name.width) // 2, PADDING + label.height + gap))
    return image


def wrap(text, font, limit):
    # Prefer balanced lines and a natural pause. Keep Chinese closing punctuation
    # on the preceding line. Paired ASCII quotes occur in the supplied manuscript.
    closing = "，。！？、；：）】》”’"
    opening = "（【《“‘"
    @lru_cache(maxsize=None)
    def width(left, right):
        return font.getlength(text[left:right])

    def may_break(at):
        if at == len(text):
            return True
        return text[at] not in closing and text[at - 1] not in opening and text[:at].count('"') % 2 == 0

    for count in range(max(1, math.ceil(width(0, len(text)) / limit)), len(text) + 1):
        ideal = width(0, len(text)) / count

        @lru_cache(maxsize=None)
        def best(start, remaining):
            if remaining == 0:
                return (0, ()) if start == len(text) else (float("inf"), ())
            answer = (float("inf"), ())
            for end in range(start + 1, len(text) + 1):
                line_width = width(start, end)
                if line_width > limit:
                    break
                if not may_break(end):
                    continue
                cost, tails = best(end, remaining - 1)
                score = (line_width - ideal) ** 2 + cost
                if end < len(text) and text[end - 1] in "，。；：":
                    score -= BODY_PX ** 2 * 4
                if score < answer[0]:
                    answer = score, (text[start:end], *tails)
            return answer

        score, lines = best(0, count)
        if math.isfinite(score):
            return lines
    raise ValueError(f"Unable to wrap {text}")


def paragraph(text, font, max_ems):
    lines = wrap(text, font, BODY_PX * max_ems)
    bboxes = [font.getbbox(line) for line in lines]
    left = min(b[0] for b in bboxes)
    right = max(b[2] for b in bboxes)
    top = min(b[1] for b in bboxes)
    bottom = max(b[3] for b in bboxes)
    step = round(BODY_PX * 1.6)
    canvas = Image.new("RGBA", (right - left + PADDING * 2, bottom - top + step * (len(lines) - 1) + PADDING * 2))
    painter = ImageDraw.Draw(canvas)
    for idx, line in enumerate(lines):
        painter.text((PADDING - left, PADDING - top + idx * step), line, font=font, fill="#e6dfd2")
    return canvas


def export(image, name):
    b = image.getbbox()
    assert b and b[0] > 0 and b[1] > 0 and b[2] < image.width and b[3] < image.height, name
    image.save(OUT / (name + ".webp"), "WEBP", lossless=True, method=6)
    return list(image.size)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    large = ImageFont.truetype(str(KAI), TITLE_PX)
    small = ImageFont.truetype(str(KAI), LABEL_PX)
    body = ImageFont.truetype(str(LI), BODY_PX)
    slates = []
    for n, (title, sentence) in enumerate(opening_sentences(), 1):
        note = "（" + sentence + "）"
        title_size = export(heading(n, title, large, small), f"{n}-title")
        desktop = export(paragraph(note, body, 30), f"{n}-note")
        mobile = export(paragraph(note, body, 17), f"{n}-note-narrow")
        slates.append(dict(heading="第" + NUMERALS[n - 1] + "章　" + title, note=note,
                           titleSize=title_size, wideSize=desktop, narrowSize=mobile))
    manifest = "// Generated by scripts/render_chapter_slates.py. Dimensions are source pixels.\n"
    manifest += "export const titleFontPx = " + str(TITLE_PX) + ", bodyFontPx = " + str(BODY_PX) + ";\n"
    manifest += "export const slates = " + json.dumps(slates, ensure_ascii=False, indent=2) + ";\n"
    (OUT / "manifest.js").write_text(manifest, encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()
