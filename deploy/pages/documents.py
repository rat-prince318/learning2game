"""Read selectable document text locally in the browser's Python worker."""
from io import BytesIO
from pathlib import PurePosixPath
import posixpath
from types import SimpleNamespace
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from pypdf import PdfReader

from backend.material_processing import MAX_PAGE_COUNT, MAX_TEXT_CHARS, validate_office_archive
from backend.office_math import paragraph_text


def pages(total):
    if total <= MAX_PAGE_COUNT:
        return range(total)
    return [round(i * (total - 1) / (MAX_PAGE_COUNT - 1)) for i in range(MAX_PAGE_COUNT)]


def paragraphs(root, ns):
    for para in root.iter(ns + "p"):
        raw = "".join(node.text or "" for node in para.iter(ns + "t"))
        yield paragraph_text(SimpleNamespace(_p=para, text=raw), lambda warning: None)


def office(data, ext, en):
    validate_office_archive(data, ext)
    with ZipFile(data) as doc:
        if ext == ".docx":
            root = ET.fromstring(doc.read("word/document.xml"))
            lines = paragraphs(root, "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}")
            for i, line in enumerate(lines, 1):
                yield (f"Paragraph {i}" if en else f"第 {i} 段", line, False)
            return
        presentation = ET.fromstring(doc.read("ppt/presentation.xml"))
        rels = ET.fromstring(doc.read("ppt/_rels/presentation.xml.rels"))
        links = {r.get("Id"): r.get("Target") for r in rels
                 if r.get("Type", "").endswith("/slide") and r.get("TargetMode") != "External"}
        refs = presentation.findall("./{*}sldIdLst/{*}sldId")
        id_attr = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
        for i in pages(len(refs)):
            location = links[refs[i].get(id_attr)]
            entry = posixpath.normpath(posixpath.join("/ppt", location)).lstrip("/")
            slide = ET.fromstring(doc.read(entry))
            lines = paragraphs(slide, "{http://schemas.openxmlformats.org/drawingml/2006/main}")
            yield (f"Slide {i+1}" if en else f"第 {i+1} 张幻灯片", "\n".join(lines), len(refs) > MAX_PAGE_COUNT)


def blocks(data, ext, en):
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
            yield (f"Page {i+1}" if en else f"第 {i+1} 页", pdf.pages[i].extract_text(), total > MAX_PAGE_COUNT)
    elif ext in {".docx", ".pptx"}:
        yield from office(data, ext, en)
    else:
        raise ValueError("unsupported format")


def read(data, filename, lang):
    if not 0 < len(data) <= 24 * 1024**2:
        raise ValueError("invalid upload size")
    source = PurePosixPath(filename.replace("\\", "/"))
    sections = []
    limit = MAX_TEXT_CHARS
    truncated = False
    for label, text, sampled in blocks(BytesIO(data), source.suffix.lower(), lang == "en"):
        text = text.strip()
        truncated |= sampled
        if not text:
            continue
        if len(text) > limit or len(sections) >= 4000:
            truncated = True
        if len(sections) >= 4000 or not limit:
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
            break
    if not sections:
        raise ValueError("no document text")
    return {"name": source.name, "sections": sections, "sampled_pages": truncated}
