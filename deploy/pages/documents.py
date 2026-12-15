"""Extract text and referenced Office figures in the browser's Python worker."""
from base64 import b64encode
from hashlib import sha256
from decimal import Decimal
from io import BytesIO
from pathlib import PurePosixPath
import posixpath
import re
from types import SimpleNamespace
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZipFile

from PIL import Image, ImageOps
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from backend.material_processing import MAX_IMAGE_PIXELS, MAX_PAGE_COUNT, MAX_TEXT_CHARS, validate_office_archive
from backend.office_math import paragraph_text

WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
CHART = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"
DRAW = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
CACHE_TAGS = {CHART + k for k in ("strCache", "strLit", "numCache", "numLit")}
MAX_PICTURES = 32
MAX_JPEG = 179_980  # At most 240,000 characters including the data URL prefix.


def pages(total):
    if total <= MAX_PAGE_COUNT:
        return range(total)
    return [round(i * (total - 1) / (MAX_PAGE_COUNT - 1)) for i in range(MAX_PAGE_COUNT)]


def paragraphs(root, ns):
    for para in root.iter(ns + "p"):
        raw = "".join(node.text or "" for node in para.iter(ns + "t"))
        yield paragraph_text(SimpleNamespace(_p=para, text=raw), lambda warning: None)


def relationships(doc, part, kind):
    """Resolve local OPC relationships only, relative to the referencing part."""
    folder, name = posixpath.split(part)
    path = f"{folder}/_rels/{name}.rels"
    try:
        root = ET.fromstring(doc.read(path))
    except (KeyError, BadZipFile, ET.ParseError):
        return {}
    result = {}
    for rel in root:
        if (rel.get("TargetMode", "Internal") != "Internal"
                or not rel.get("Type", "").endswith("/" + kind)):
            continue
        target = unquote(rel.get("Target", ""))
        entry = posixpath.normpath(posixpath.join("/" + folder, target)).lstrip("/")
        prefix = part.split("/")[0] + "/"
        if kind == "image" and not entry.startswith(prefix + "media/"):
            continue
        if kind == "chart" and not entry.startswith(prefix + "charts/"):
            continue
        result[rel.get("Id")] = entry
    return result


def chart_values(node, date_axis=False):
    """Read indexed chart caches, never formulas or linked workbooks."""
    if node is None:
        return {}
    cache = next((n for n in node.iter() if n.tag in CACHE_TAGS), None)
    if cache is None or node.find(CHART + "multiLvlStrRef") is not None:
        return {}
    numeric = cache.tag in (CHART + "numCache", CHART + "numLit")
    if date_axis and numeric:
        return {}  # The workbook determines whether the epoch is 1900 or 1904.
    fmt_default = cache.findtext(CHART + "formatCode", "General")
    points = {}
    for point in cache.findall(CHART + "pt"):
        idx = point.get("idx", "")
        value = point.findtext(CHART + "v", "").strip()
        if not idx.isdecimal() or not value or len(value) > 120 or value.startswith("#"):
            continue
        if numeric:
            fmt = point.get("formatCode", fmt_default)
            # Only values with an unambiguous display scale can be used directly.
            if not re.fullmatch(r"general|[0#,]*[0#](?:\.[0#]+)?%?", fmt, re.I):
                continue
            if not re.fullmatch(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[Ee][+-]?\d+)?", value):
                continue
            if fmt.endswith("%"):
                # Shift the decimal point exactly for a plain percentage.
                if "e" in value.lower() or len(value) > 24:
                    continue
                value = format(Decimal(value) * 100, "f") + "%"
        if idx in points:
            return {}  # Ambiguous cache.
        points[idx] = value
    return points


def chart_lines(root, en):
    """Match each series to its own category cache by index, preserving gaps."""
    plot = root.find("./{*}chart/{*}plotArea")
    if plot is None:
        return
    title = "".join(t.text or "" for t in root.findall("./{*}chart/{*}title//{*}t"))[:90]
    has_dates = plot.find(CHART + "dateAx") is not None
    for pos, series in enumerate(plot.findall("./*/{*}ser"), 1):
        labels = chart_values(series.find(CHART + "cat"), has_dates)
        values = chart_values(series.find(CHART + "val"))
        if series.find(CHART + "xVal") is not None:
            labels = chart_values(series.find(CHART + "xVal"), has_dates)
            values = chart_values(series.find(CHART + "yVal"))
        name = series.findtext("./{*}tx/{*}v") or series.findtext("./{*}tx/{*}strRef/{*}strCache/{*}pt/{*}v")
        prefix = (title + " / " if title else "") + (
            name[:90] if name else (f"Series {pos}" if en else f"系列 {pos}"))
        line = prefix
        for idx, value in values.items():
            if idx not in labels:
                continue
            item = f"{labels[idx]} = {value}"
            if len(line) + len(item) > 470:
                yield line
                line = prefix
            line += (" | " if line == prefix else ", ") + item
        if line != prefix:
            yield line


def charts(doc, root, links, label, visited, en):
    for n, chart in enumerate(root.iter(CHART + "chart"), 1):
        entry = links.get(chart.get(REL + "id"))
        if not entry or entry in visited or len(visited) >= MAX_PAGE_COUNT:
            continue
        visited.add(entry)
        try:
            if doc.getinfo(entry).file_size > 2 * 1024**2:
                continue
            data = ET.fromstring(doc.read(entry))
            ref = f"{label}, chart {n}" if en else f"{label}，图表 {n}"
            for line in chart_lines(data, en):
                yield ref, line, False
        except (KeyError, BadZipFile, ET.ParseError, ValueError):
            continue


def crop_rect(rect):
    """Office stores the fraction removed from each edge in 1/1000 percent."""
    def edge(key):
        value = rect.get(key, "0")
        return max(0., min(1., float(value[:-1]) / 100 if value.endswith("%") else int(value) / 100_000))
    return edge("l"), edge("t"), 1 - edge("r"), 1 - edge("b")


def jpeg(raw, crop):
    with Image.open(BytesIO(raw), formats=("PNG", "JPEG", "GIF", "BMP", "WEBP", "TIFF")) as source:
        if source.width * source.height > MAX_IMAGE_PIXELS or getattr(source, "is_animated", False):
            raise ValueError("Oversized or animated figure")
        if crop:
            box = tuple(round(v * side) for v, side in zip(crop, source.size * 2))
            image = source.crop(box)
        else:
            image = source
        short, long = sorted(image.size)
        if short < 20 or long < 88:
            return None
        image.thumbnail((1280, 1280))
        rgba = ImageOps.exif_transpose(image).convert("RGBA")
        canvas = Image.new("RGB", rgba.size, "white")
        canvas.paste(rgba, mask=rgba.getchannel("A"))
        if all(high - low < 8 for low, high in canvas.getextrema()):
            return None
        for side, quality in ((1280, 88), (1280, 72), (1050, 64), (800, 57), (560, 48)):
            canvas.thumbnail((side, side))
            out = BytesIO()
            canvas.save(out, format="JPEG", quality=quality)
            if out.tell() <= MAX_JPEG:
                return out.getvalue(), min(long, 1280) + min(short, 720)
        raise ValueError("JPEG limit")


class OfficeFigures:
    """Only inspect the visible drawing relationships, never the entire media directory."""
    def __init__(self, en):
        self.en = en
        self.entries = {}
        self.detected = self.filtered = self.skipped = 0

    def collect(self, element, links, label, context):
        number = 0
        ignored = set()
        for shape in element.iterfind(".//{*}pic"):
            prop = shape.find("./{*}nvPicPr/{*}cNvPr")
            extent = shape.find("./{*}spPr/{*}xfrm/{*}ext")
            hidden = prop is not None and prop.get("hidden") in ("1", "true")
            if extent is not None:
                try:
                    # Filter physically tiny logos even when exported at high DPI.
                    area = int(extent.get("cx", "0")) * int(extent.get("cy", "0"))
                    hidden |= 0 < area < 0.12 * 914400**2
                except ValueError:
                    pass
            if hidden:
                ignored.update(shape.findall("./{*}blipFill"))
        for fill in element.iter():
            if fill.tag.endswith("}blipFill"):
                blip = fill.find(DRAW + "blip")
                if blip is None:
                    continue
                rid = blip.get(REL + "embed")
                rect = fill.find(DRAW + "srcRect")
            elif fill.tag == "{urn:schemas-microsoft-com:vml}imagedata":
                rid = fill.get(REL + "id")
                rect = None
            else:
                continue
            number += 1
            self.detected += 1
            if fill in ignored:
                self.filtered += 1
                continue
            if any(k.startswith("crop") for k in fill.attrib):
                # Old VML crop annotations use different units. Do not upload
                # unseen portions of such illustrations.
                self.skipped += 1
                continue
            try:
                key = (links[rid], crop_rect(rect) if rect is not None else None)
            except (KeyError, ValueError, OverflowError):
                self.skipped += 1
                continue
            if key in self.entries:
                self.filtered += 1
                continue
            name = f"{label}, figure {number}" if self.en else f"{label}，图 {number}"
            self.entries[key] = name, " ".join(context.split())[:400]

    def finish(self, doc):
        # Sample across the whole handout before decoding. Bound CPU work even
        # for highly compressed decks with thousands of individual drawings.
        entries = list(self.entries.items())
        chosen = pages(len(entries))
        self.skipped += len(entries) - len(chosen)
        seen = set()
        figures = []
        for index in chosen:
            (part, crop), (label, context) = entries[index]
            try:
                result = jpeg(doc.read(part), crop)
            except (OSError, ValueError, OverflowError, KeyError, SyntaxError, Image.DecompressionBombError,
                    BadZipFile, RuntimeError, NotImplementedError):
                self.skipped += 1
                continue
            if not result:
                self.filtered += 1
                continue
            data, size = result
            digest = sha256(data).digest()
            if digest in seen:
                self.filtered += 1
                continue
            seen.add(digest)
            figures.append({"ref": label, "context": context, "score": size,
                            "data": "data:image/jpeg;base64," + b64encode(data).decode("ascii")})
        if len(figures) > MAX_PICTURES:
            # Select the strongest candidate in each interval, retaining the document order.
            total = len(figures)
            self.skipped += total - MAX_PICTURES
            figures = [max(figures[i * total // MAX_PICTURES:(i + 1) * total // MAX_PICTURES],
                           key=lambda f: f["score"]) for i in range(MAX_PICTURES)]
        return {"figures": figures, "detected": self.detected, "filtered": self.filtered,
                "skipped": self.skipped}


def office(data, ext, en, visuals):
    validate_office_archive(data, ext)
    images = OfficeFigures(en)
    visited = set()
    with ZipFile(data) as doc:
        if ext == ".docx":
            part = "word/document.xml"
            root = ET.fromstring(doc.read(part))
            links = relationships(doc, part, "image")
            chart_parts = relationships(doc, part, "chart")
            lines = list(paragraphs(root, WORD))
            for i, (para, line) in enumerate(zip(root.iter(WORD + "p"), lines)):
                label = f"Paragraph {i+1}" if en else f"第 {i+1} 段"
                previous = lines[i-1][-120:] if i else ""
                following = lines[i+1][:120] if i+1 < len(lines) else ""
                context = " ".join([previous, line[:150], following])
                images.collect(para, links, label, context)
                yield (label, line, False)
                yield from charts(doc, para, chart_parts, label, visited, en)
        else:
            part = "ppt/presentation.xml"
            presentation = ET.fromstring(doc.read(part))
            links = relationships(doc, part, "slide")
            refs = presentation.findall("./{*}sldIdLst/{*}sldId")
            for i in pages(len(refs)):
                entry = links[refs[i].get(REL + "id")]
                slide = ET.fromstring(doc.read(entry))
                label = f"Slide {i+1}" if en else f"第 {i+1} 张幻灯片"
                text = "\n".join(paragraphs(slide, DRAW))
                shapes = slide.find("./{*}cSld/{*}spTree")
                yield (label, text, len(refs) > MAX_PAGE_COUNT)
                if shapes is not None and slide.get("show", "1") not in ("0", "false"):
                    images.collect(shapes, relationships(doc, entry, "image"), label, text[:1200])
                    yield from charts(doc, shapes, relationships(doc, entry, "chart"), label, visited, en)
        visuals.update(images.finish(doc))


def blocks(data, ext, en, visuals):
    if ext in {".txt", ".md", ".markdown"}:
        raw = data.getvalue()
        if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            text = raw.decode("utf-16")
        else:
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = raw.decode("gb18030")
        for i, line in enumerate(text.splitlines(), 1):
            yield (f"Line {i}" if en else f"第 {i} 行", line, False)
    elif ext == ".pdf":
        pdf = PdfReader(data, strict=False)
        total = len(pdf.pages)
        for i in pages(total):
            try:
                text = pdf.pages[i].extract_text()
            except (PdfReadError, ValueError, KeyError, TypeError, IndexError, OverflowError):
                text = ""  # The local PDF renderer can still read the visible page.
            yield (f"Page {i+1}" if en else f"第 {i+1} 页", text, total > MAX_PAGE_COUNT)
    elif ext in {".docx", ".pptx"}:
        yield from office(data, ext, en, visuals)
    else:
        raise ValueError("unsupported format")


def read(data, filename, lang):
    if not 0 < len(data) <= 24 * 1024**2:
        raise ValueError("invalid upload size")
    source = PurePosixPath(filename.replace("\\", "/"))
    ext = source.suffix.lower()
    sections, visuals = [], {}
    limit = MAX_TEXT_CHARS
    truncated = False
    for label, text, sampled in blocks(BytesIO(data), ext, lang == "en", visuals):
        text = text.strip()
        truncated |= sampled
        if not text:
            continue
        if len(text) > limit or len(sections) >= 4000:
            truncated = True
        if len(sections) >= 4000 or not limit:
            if ext in {".docx", ".pptx"}:
                continue  # Finish collecting image references in the remaining Office pages.
            break
        text = text[:limit]
        for line in text.splitlines():
            if len(sections) >= 4000:
                truncated = True
                break
            for index in range(0, len(line), 1080):
                fragment = line[index:index + 1160].strip()
                if fragment:
                    sections.append({"ref": f"{source.name} / {label}", "text": fragment})
        limit -= len(text)
        if not limit:
            truncated = True
            if ext not in {".docx", ".pptx"}:
                break
    if not sections and ext != ".pdf" and not visuals.get("detected"):
        raise ValueError("no document text")
    return {"name": source.name, "sections": sections, "sampled_pages": truncated, "visuals": visuals}
