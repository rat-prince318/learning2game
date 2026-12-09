"""Universal LLM-powered multi-discipline course ingestion & real-time progress compiler for NOESIS MATRIX."""

from __future__ import annotations

import base64
import concurrent.futures
from copy import deepcopy
import hashlib
import io
import json
import math
import os
import random
import re
import threading
import time
from pathlib import Path
from typing import Any
from uuid import uuid4

from PIL import Image, ImageOps

from ..db import connection
from .. import activity
from ..noesis_storage import store_campaign
from ..material_processing import MaterialError, validate_office_archive
from ..office_math import paragraph_text
from . import noesis_course_language as course_language
from .noesis_engine import build_campaign_view, create_campaign
from .noesis_i18n import localize_archetype, normalize_lang
from .noesis_profiles import authoring_profile
from .noesis_provider import RequestBudget, ProviderError, endpoint_host
from .noesis_course_agent import CourseAgent, check_source_refs, source_manifest

# In-memory real-time progress registry (thread-safe) for responsive progress-bar polling
_JOBS_LOCK = threading.Lock()
_PDF_LOCK = threading.Lock()
_INGEST_JOBS: dict[str, dict[str, Any]] = {}

SUPPORTED_SUFFIXES = {".pdf", ".pptx", ".docx", ".txt", ".md", ".png", ".jpg", ".jpeg", ".webp"}
MAX_UPLOAD_FILE_BYTES = 96 * 1024 * 1024
MAX_INGEST_PAGES = 600
# Lecture PDFs often represent every formula as vector drawing. A small limit
# applied in page order silently discarded the second half of ordinary
# 20-30 page handouts. Keep a bounded document budget, but cover a typical
# lecture in full before reporting any omitted visual pages.
MAX_SCANNED_RENDERS_PER_DOC = 32
JOB_TTL_SECONDS = 30 * 60


def _is_boilerplate_text(text: str) -> bool:
    """Filter out pure ISBN/copyright pages or pure dot-leader Table of Contents pages in large textbooks."""
    s = text.strip()
    if not s:
        return True
    if len(s) < 360 and re.search(r"图书在版编目|CIP数据|ISBN\s*978|版权所有.*侵权必究|All rights reserved", s, re.I):
        return True
    lines = [ln.strip() for ln in s.splitlines() if ln.strip()]
    if len(lines) >= 6:
        toc_lines = sum(1 for ln in lines if re.search(r"(\.{3,}|…{2,}|-{4,})\s*\d+\s*$", ln))
        if toc_lines / len(lines) >= 0.55:
            return True
    return False


def detect_material_genre(filenames: list[str], units: list[dict[str, Any]]) -> tuple[str, str]:
    """Detect material genre across 7 canonical educational material types & return (genre_label, strategy_hint)."""
    joined_names = " ".join(filenames).lower()
    sample_text = "\n".join((u.get("text") or "")[:900] for u in units[:18])
    total_pages = len(units)
    has_images_only = sum(1 for u in units if u.get("image_b64") and len(u.get("text") or "") < 30)

    if re.search(r"lesson\s+plan|teaching\s+plan|教案|教学设计|课时分配|教学目标|学情分析|板书设计|教学反思|导入新课", joined_names + "\n" + sample_text, re.I):
        return "课程教案", "自动剥离课时/板书等教务外壳，直取本课核心学科知识"
    if re.search(r"试题册|习题集|刷题|题库|练习册|workbook|problem\s*set", joined_names + "\n" + sample_text, re.I):
        return "专项试题册", "自动聚类零散习题为母题模型，提炼通法公式与高频陷阱"
    if re.search(r"(?<![a-z])(?:exam|midterm|final\s+exam|examination)(?![a-z])|试卷|期末考试|期中考试|真题|模拟卷|闭卷|密封线内|单项选择题.*分\)", joined_names + "\n" + sample_text, re.I):
        return "考场试卷", "无视是否有标准答案，从考题逆向还原底层核心定理与考点体系"
    if any(fn.lower().endswith(".pptx") for fn in filenames) or re.search(r"幻灯片|课件|lecture\s*\d+|slide", joined_names + "\n" + sample_text, re.I):
        if total_pages <= 120:
            return "课堂课件", "将提纲式幻灯片与残缺公式还原为逻辑完整的零基础四段式秘籍"
    if re.search(r"笔记|速记|手记|复习总结|错题本|notes", joined_names, re.I) or (
        has_images_only > 0 and total_pages <= 8
    ):
        return "学习笔记", "补全口语缩写与速记省略前提，纠偏并构建严谨概念卡片"
    if total_pages >= 65 or re.search(r"教材|教科书|第[一二三四五六七八九十\d]+章.*第[一二三四五六七八九十\d]+节|textbook", joined_names + "\n" + sample_text, re.I):
        return "系统教材", "跨章节均匀采样全书核心脉络，自动过滤目录与版权冗余页"
    return "课程讲义", "深度解析定义、公式推导链、正反例与适用边界"


def resolve_llm_config() -> dict[str, str] | None:
    """Resolve the best available OpenAI-compatible LLM endpoint for course extraction."""
    # 1. Explicit Noesis / Generic OpenAI-compatible env
    explicit_key = os.getenv("NOESIS_LLM_API_KEY") or os.getenv("LLM_API_KEY")
    if explicit_key:
        return {
            "provider": "custom",
            "base_url": os.getenv("NOESIS_LLM_BASE_URL") or os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
            "api_key": explicit_key,
            "model": os.getenv("NOESIS_LLM_MODEL") or os.getenv("LLM_TEXT_MODEL", "gpt-4o-mini"),
            "vision_model": os.getenv("NOESIS_VISION_MODEL") or os.getenv("LLM_VISION_MODEL", "gpt-4o"),
        }

    # 2. Official DeepSeek API. Current Flash accepts text and image inputs.
    deepseek_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if deepseek_key:
        model = os.getenv("DEEPSEEK_MODEL", "deepseek-flash").strip() or "deepseek-flash"
        return {
            "provider": "deepseek",
            "base_url": os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/"),
            "api_key": deepseek_key,
            "model": model,
            "vision_model": os.getenv("DEEPSEEK_VISION_MODEL", "").strip() or model,
        }

    # 3. Explicit LMUAI environment configuration only.
    lmu_key = os.getenv("LMUAI_API_KEY", "").strip()
    if lmu_key:
        return {
            "provider": "lmuai",
            "base_url": os.getenv("LMUAI_BASE_URL", "https://api.lmuai.ai/v1").rstrip("/"),
            "api_key": lmu_key,
            "model": os.getenv("NOESIS_LMUAI_MODEL", "claude-haiku-4-5"),
            "vision_model": "claude-haiku-4-5",
        }

    # 4. Alibaba Bailian DashScope
    dash_key = os.getenv("DASHSCOPE_API_KEY", "").strip()
    if dash_key:
        return {
            "provider": "dashscope",
            "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "api_key": dash_key,
            "model": "qwen-plus",
            "vision_model": "qwen-vl-plus",
        }

    return None


def ingest_capabilities(mode: str) -> dict:
    """Offline is authoritative: never resolve or probe credentials for another mode."""
    empty = {"provider": None, "provider_host": None, "text_model": None, "vision_model": None}
    if mode != "live":
        return {"mode": "offline", "available": True, "external_models": False, **empty}
    cfg = resolve_llm_config()
    if not cfg:
        return {"mode": "unavailable", "available": False, "external_models": False, **empty}
    try:
        hostname = endpoint_host(cfg.get("base_url"))
    except ProviderError:
        return {"mode": "unavailable", "available": False, "external_models": False, **empty}
    return {"mode": "live", "available": True, "external_models": True,
            "provider": cfg["provider"], "provider_host": hostname,
            "text_model": cfg["model"], "vision_model": cfg["vision_model"]}


def _encode_image_jpeg(raw_bytes: bytes, max_side: int = 1400) -> str:
    with Image.open(io.BytesIO(raw_bytes)) as im:
        if im.width * im.height > 16_000_000 or getattr(im, "n_frames", 1) != 1:
            raise MaterialError("请提供不超过 1600 万像素的单张静态图片。")
        oriented = ImageOps.exif_transpose(im).convert("RGBA")
        oriented.thumbnail((max_side, max_side))
        bg = Image.new("RGB", oriented.size, "white")
        bg.paste(oriented, mask=oriented.getchannel("A"))
        buf = io.BytesIO()
        bg.save(buf, format="JPEG", quality=85)
        return base64.b64encode(buf.getvalue()).decode("ascii")


def _parse_document_pages(filename: str, raw_bytes: bytes, lang: str = "zh") -> list[dict[str, Any]]:
    """Read bounded page/section units, retaining mixed text and image content."""
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise MaterialError(f"暂不支持的文件格式：{suffix}（支持 PDF、PPTX、DOCX、TXT、MD、PNG、JPG）")
    if len(raw_bytes) > MAX_UPLOAD_FILE_BYTES:
        raise MaterialError(f"文件《{filename}》超过 96MB 上限，请压缩或按章上传。")

    units: list[dict[str, Any]] = []

    if suffix in {".txt", ".md"}:
        text = raw_bytes.decode("utf-8-sig", errors="replace").strip()
        if not text:
            raise MaterialError(f"文件《{filename}》内容为空。")
        # Split by headings or ~2200-char paragraph chunks
        paras = [p.strip() for p in re.split(r"\n{2,}", text) if p.strip()]
        buf, buf_len, idx = [], 0, 1
        for p in paras:
            if buf and buf_len + len(p) > 2200:
                units.append({"label": f"{filename}, section {idx}" if lang == "en" else f"{filename} 第 {idx} 节", "page": idx, "text": "\n\n".join(buf)})
                idx += 1
                buf, buf_len = [], 0
            buf.append(p)
            buf_len += len(p)
        if buf:
            units.append({"label": f"{filename}, section {idx}" if lang == "en" else f"{filename} 第 {idx} 节", "page": idx, "text": "\n\n".join(buf)})
        return units

    if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
        b64 = _encode_image_jpeg(raw_bytes)
        return [{"label": f"{filename}, image" if lang == "en" else f"{filename} 图示页", "page": 1, "text": "", "image_b64": b64}]

    if suffix == ".pdf":
        import pymupdf

        raw_units: list[dict[str, Any]] = []
        scanned_renders = 0
        with _PDF_LOCK, pymupdf.open(stream=raw_bytes, filetype="pdf") as doc:
            if doc.needs_pass:
                raise MaterialError(f"PDF《{filename}》受密码保护，请上传无密码版本。")
            total_pages = len(doc)
            page_limit_applied = total_pages > MAX_INGEST_PAGES
            total = min(total_pages, MAX_INGEST_PAGES)
            for pno in range(1, total + 1):
                page = doc[pno - 1]
                blocks = []
                for blk in page.get_text(
                    "blocks",
                    sort=True,
                    flags=pymupdf.TEXTFLAGS_BLOCKS & ~pymupdf.TEXT_PRESERVE_IMAGES,
                ):
                    if blk[6] == 0:
                        t = blk[4].strip()
                        if t and not re.fullmatch(r"[\d\s/第页—\-]+", t):
                            blocks.append(t)
                page_text = "\n".join(blocks).strip()
                item: dict[str, Any] = {
                    "label": f"{filename}, p. {pno}" if lang == "en" else f"{filename} 第 {pno} 页",
                    "page": pno,
                    "text": page_text,
                }
                visual = bool(page.get_images(full=False)) or len(page.get_drawings()) >= 3 or len(page_text) < 25
                if visual and scanned_renders < MAX_SCANNED_RENDERS_PER_DOC:
                    long_side = max(page.rect.width, page.rect.height, 1.0)
                    zoom = min(1.8, 1300.0 / long_side)
                    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csRGB, alpha=False)
                    item["image_b64"] = _encode_image_jpeg(pix.tobytes("png"))
                    scanned_renders += 1
                elif visual:
                    item.setdefault("parse_omissions", []).append("image_limit")
                if page_text or item.get("image_b64") or item.get("parse_omissions"):
                    raw_units.append(item)
        # Filter pure ISBN/TOC boilerplate pages when substantive pages exist
        filtered = [u for u in raw_units if u.get("image_b64") or u.get("parse_omissions") or not _is_boilerplate_text(u.get("text") or "")]
        units = filtered if len(filtered) >= 2 else raw_units
        if not units:
            raise MaterialError(f"未能从《{filename}》读取到有效页面内容。")
        if page_limit_applied:
            units[0].setdefault("parse_omission_details", []).append({"scope": "source", "reason": "page_limit",
                "label": (f"{filename}, pages {MAX_INGEST_PAGES + 1}-{total_pages}" if lang == "en" else
                          f"{filename} 第 {MAX_INGEST_PAGES + 1}-{total_pages} 页")})
        return units

    # Office archives (.pptx / .docx)
    validate_office_archive(io.BytesIO(raw_bytes), suffix)

    if suffix == ".pptx":
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE

        prs = Presentation(io.BytesIO(raw_bytes))
        image_count = 0
        for s_idx, slide in enumerate(prs.slides, start=1):
            if s_idx > MAX_INGEST_PAGES:
                break
            lines: list[str] = []
            slide_images = []
            omissions = []
            for shape in slide.shapes:
                if shape.has_table:
                    for row in shape.table.rows:
                        cells = [" ".join(paragraph_text(p, lambda _: None).split()) for c in row.cells for p in c.text_frame.paragraphs]
                        row_txt = " | ".join(c for c in cells if c)
                        if row_txt:
                            lines.append(row_txt)
                elif shape.has_text_frame:
                    txt = "\n".join(paragraph_text(p, lambda _: None) for p in shape.text_frame.paragraphs).strip()
                    if txt:
                        lines.append(txt)
                elif shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                    if image_count >= MAX_SCANNED_RENDERS_PER_DOC:
                        omissions.append("image_limit")
                        continue
                    try:
                        slide_images.append(_encode_image_jpeg(shape.image.blob, max_side=1100))
                        image_count += 1
                    except (OSError, ValueError):
                        omissions.append("unreadable_image")
            joined = "\n".join(lines).strip()
            if joined or slide_images or omissions:
                u: dict[str, Any] = {"label": f"{filename}, slide {s_idx}" if lang == "en" else f"{filename} 第 {s_idx} 页幻灯片", "page": s_idx, "text": joined}
                if slide_images:
                    u["image_b64"] = slide_images[0]
                    u["image_blobs"] = slide_images
                if omissions:
                    u["parse_omissions"] = omissions
                units.append(u)
        if not units:
            raise MaterialError(f"PPTX《{filename}》中未找到可读取内容。")
        if len(prs.slides) > MAX_INGEST_PAGES:
            units[0].setdefault("parse_omission_details", []).append({"scope": "source", "reason": "page_limit",
                "label": (f"{filename}, slides {MAX_INGEST_PAGES + 1}-{len(prs.slides)}" if lang == "en" else
                          f"{filename} 第 {MAX_INGEST_PAGES + 1}-{len(prs.slides)} 张幻灯片")})
        return units

    if suffix == ".docx":
        import docx
        from docx.table import Table
        from docx.text.paragraph import Paragraph

        doc = docx.Document(io.BytesIO(raw_bytes))
        chunks: list[str] = []
        images: list[str] = []
        omissions: list[str] = []
        cur_len = 0
        sec_idx = 1
        section_start, section_end = 1, 0
        image_count = 0

        def flush_section():
            if not chunks and not images:
                return
            unit = {"label": (f"{filename}, body blocks {section_start}-{section_end} (paragraphs/tables)" if lang == "en"
                              else f"{filename} 正文第 {section_start}-{section_end} 个段落/表格块"),
                    "page": None, "text": "\n".join(chunks)}
            if images:
                unit.update(image_b64=images[0], image_blobs=list(images))
            if omissions:
                unit["parse_omissions"] = list(omissions)
            units.append(unit)

        for block_index, child in enumerate(doc.element.body.iterchildren(), 1):
            tag = child.tag.rsplit("}", 1)[-1]
            if tag not in {"p", "tbl"}:
                continue
            line = ""
            if tag == "p":
                line = paragraph_text(Paragraph(child, doc), lambda _: None).strip()
            elif tag == "tbl":
                rows = []
                for row in Table(child, doc).rows:
                    cells = [" ".join(paragraph_text(p, lambda _: None).split()) for c in row.cells for p in c.paragraphs]
                    rt = " | ".join(c for c in cells if c)
                    if rt:
                        rows.append(rt)
                line = "\n".join(rows)
            if (chunks or images) and cur_len + len(line) > 2200:
                flush_section()
                sec_idx += 1
                chunks, images, omissions, cur_len = [], [], [], 0
            if not chunks and not images:
                section_start = block_index
            section_end = block_index
            for blip in child.iter("{http://schemas.openxmlformats.org/drawingml/2006/main}blip"):
                rid = blip.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed")
                if image_count >= MAX_SCANNED_RENDERS_PER_DOC:
                    omissions.append("image_limit")
                    continue
                try:
                    images.append(_encode_image_jpeg(doc.part.related_parts[rid].blob, max_side=1100))
                    image_count += 1
                except (KeyError, OSError, ValueError):
                    omissions.append("unreadable_image")
            if line:
                chunks.append(line)
            cur_len += len(line)
        flush_section()
        if not units:
            raise MaterialError(f"DOCX《{filename}》中未找到正文内容。")
        return units

    raise MaterialError("无法解析该文件。")


def parse_document_pages(filename: str, raw_bytes: bytes, lang: str = "zh") -> list[dict[str, Any]]:
    """Assign stable source identity while keeping image bytes only in the worker's memory."""
    filename = Path(filename).name
    units = _parse_document_pages(filename, raw_bytes, lang)
    fingerprint = hashlib.sha256(raw_bytes).hexdigest()
    for index, unit in enumerate(units, 1):
        seed = f"{fingerprint}:{filename}:{unit.get('page', index)}:{index}"
        text = unit.get("text", "")
        unit.update(source_id="src-" + hashlib.sha256((seed + ":text").encode()).hexdigest()[:24],
                    filename=filename, sha256=hashlib.sha256(text.encode("utf-8")).hexdigest())
        blobs = unit.pop("image_blobs", None) or ([unit["image_b64"]] if unit.get("image_b64") else [])
        unit["images"] = []
        for image_index, blob in enumerate(blobs, 1):
            unit["images"].append({
                "source_id": "src-" + hashlib.sha256((seed + f":image:{image_index}").encode()).hexdigest()[:24],
                "label": f"{unit['label']} / image {image_index}", "filename": filename,
                "page": unit.get("page", index), "image_b64": blob,
                "sha256": hashlib.sha256(base64.b64decode(blob)).hexdigest(),
            })
    return units


def group_into_chapter_windows(all_units: list[dict[str, Any]], target_chapters: int | None = None) -> list[list[dict[str, Any]]]:
    """Partition extracted page/slide units into 2..7 balanced chapter windows."""
    n = len(all_units)
    if n == 0:
        return []
    if target_chapters is None:
        if n <= 3:
            k = 1
        elif n <= 10:
            k = 2
        elif n <= 22:
            k = 3
        elif n <= 40:
            k = 4
        elif n <= 65:
            k = 5
        else:
            k = 6
    else:
        k = max(1, min(7, target_chapters))

    k = min(k, n)
    windows: list[list[dict[str, Any]]] = []
    for i in range(k):
        start = round(i * n / k)
        end = round((i + 1) * n / k)
        if end > start:
            windows.append(all_units[start:end])
    return windows


def _shuffle_question_options(q: dict[str, Any], seed_str: str) -> dict[str, Any]:
    """Deterministically shuffle options so correct answers are evenly distributed across 0..3."""
    opts = [str(o).strip() for o in (q.get("options") or [])[:4]]
    correct_idx = q["correct"]

    rng = random.Random(hashlib.md5(seed_str.encode("utf-8")).hexdigest())
    indexed = list(enumerate(opts))
    rng.shuffle(indexed)
    new_opts = [txt for _, txt in indexed]
    new_correct = next(i for i, (orig_i, _) in enumerate(indexed) if orig_i == correct_idx)
    return {
        "difficulty": q.get("difficulty") if q.get("difficulty") in ("easy", "medium", "hard") else "medium",
        "prompt": str(q.get("prompt") or "").strip(),
        "options": new_opts,
        "correct": new_correct,
        "hint": q["hint"].strip(),
        "explanation": q["explanation"].strip(),
    }


def _assign_chapter_layout(ch_idx: int, total_ch: int, raw_ch: dict[str, Any], lang: str) -> dict[str, Any]:
    ch_id = f"up-ch-{ch_idx}"
    angle = ((ch_idx - 1) / max(1, total_ch)) * math.pi * 2 - math.pi * 0.72
    pos3d = [round(math.cos(angle) * 7.35, 2), 0.35 if ch_idx % 2 == 1 else 0.95, round(math.sin(angle) * 4.95, 2)]

    raw_nodes = (raw_ch.get("nodes") or [])[:7]
    count = len(raw_nodes)
    # Assign balanced Meso facility roles: beacons first, mine/drills middle, fortress last!
    roles: list[str] = []
    for i in range(count):
        if i == count - 1:
            roles.append("fortress")
        elif i == 0 or (i == 1 and count >= 5):
            roles.append("beacon")
        elif i == 2 or (count <= 4 and i == 1):
            roles.append("mine")
        else:
            roles.append("drill")

    # Clean 2-row topological coordinates in [-0.88 .. +0.88]
    coords: list[list[float]] = []
    if count <= 3:
        xs = [-0.72, 0.0, 0.75][:count]
        coords = [[x, 0.0] for x in xs]
    else:
        top_n = math.ceil((count - 1) / 2)
        bot_n = (count - 1) - top_n
        for t_i in range(top_n):
            tx = -0.78 + (1.25 * t_i / max(1, top_n - 1)) if top_n > 1 else -0.35
            coords.append([round(tx, 2), -0.52])
        for b_i in range(bot_n):
            bx = -0.68 + (1.25 * b_i / max(1, bot_n - 1)) if bot_n > 1 else 0.0
            coords.append([round(bx, 2), 0.52])
        coords.append([0.84, 0.0])  # Fortress on right command apex

    node_ids = [f"{ch_id}-n{i + 1}" for i in range(count)]
    compiled_nodes: list[dict[str, Any]] = []

    for idx, rn in enumerate(raw_nodes):
        nid = node_ids[idx]
        role = roles[idx]
        if idx == 0 or (idx == 1 and role == "beacon"):
            prereq = []
        elif role == "fortress":
            prereq = node_ids[max(0, count - 3) : count - 1]
        else:
            prereq = [node_ids[max(0, idx - 2)]] if idx >= 2 else [node_ids[0]]

        # Accept either spelling of a known archetype; use the same canonical fallback in both editions.
        arch = localize_archetype(localize_archetype(rn.get("archetype") or "", "en"), lang)
        man = rn["manual"]
        topic = rn["topic"].strip()
        fac_name = (rn.get("facility_name") or topic).strip()
        raw_qs = rn.get("questions") or []
        valid_qs: list[dict[str, Any]] = []
        for q in raw_qs:
            if course_language.valid_question(q, lang):
                qid = f"{nid}-q{len(valid_qs) + 1}"
                shuf = _shuffle_question_options(q, qid)
                shuf["id"] = qid
                valid_qs.append(shuf)
        if not valid_qs:
            raise CourseImportError("questions")

        compiled_nodes.append(
            {
                "id": nid,
                "code": f"C{ch_idx}-{idx + 1:02d}",
                "chapter_id": ch_id,
                "name": fac_name,
                "topic": topic,
                "archetype": arch,
                "role": role,
                "prereq": prereq,
                "pos2d": coords[idx],
                "manual": {
                    **{k: man[k].strip() for k in ("intuition", "core", "example", "pitfall")},
                    "source": str(man.get("source") or ("Course materials" if lang == "en" else "课程资料")).strip(),
                },
                "source_refs": deepcopy(rn.get("source_refs", [])),
                "questions": valid_qs,
            }
        )

    boss_cycle = ["cipher", "arbiter_boss", "architect"]
    return {
        "id": ch_id,
        "index": ch_idx,
        "code": f"SECTOR {ch_idx:02d}",
        "name": str(raw_ch.get("chapter_name") or (f"Sector {ch_idx}" if lang == "en" else f"第 {ch_idx} 知识星域")).strip(),
        "subtitle": str(raw_ch.get("subtitle") or ("Topics from your course" if lang == "en" else "课程知识点")).strip(),
        "discipline": str(raw_ch.get("discipline") or ("Course materials" if lang == "en" else "跨学科课程")).strip(),
        "boss_id": boss_cycle[(ch_idx - 1) % len(boss_cycle)],
        "boss_hp": min(22, 10 + (ch_idx - 1) * 2),
        "pos3d": pos3d,
        "prereq_chapters": [] if ch_idx == 1 else [f"up-ch-{ch_idx - 1}"],
        "nodes": compiled_nodes,
    }


# ==============================================================================
# Background Job Orchestrator with Real-Time Granular Progress Updates
# ==============================================================================

def _update_job(job_id: str, **fields: Any) -> None:
    terminal_updated_at = None
    with _JOBS_LOCK:
        if job_id in _INGEST_JOBS:
            _INGEST_JOBS[job_id].update(fields)
            _INGEST_JOBS[job_id]["updated_at"] = time.time()
            if _INGEST_JOBS[job_id]["status"] in {"completed", "failed"}:
                terminal_updated_at = _INGEST_JOBS[job_id]["updated_at"]
    if terminal_updated_at is not None:
        # Keep only identifiers in the timer: its callback must not retain course
        # text, source images, model credentials or the application object.
        timer = threading.Timer(JOB_TTL_SECONDS, _expire_terminal_job, args=(job_id, terminal_updated_at))
        timer.daemon = True
        timer.start()


def _record_activity(job_id, record):
    with _JOBS_LOCK:
        job = _INGEST_JOBS.get(job_id)
        if job is None or job["status"] in activity.TERMINAL:
            return
        events = job.setdefault("activity_events", [])
        item = activity.public_event({**record, "seq": len(events) + 1})
        if item and len(events) < activity.MAX_EVENTS:
            events.append(item)


def _observed_window(job_id, mode, *args, **kwargs):
    with activity.context(lambda record: _record_activity(job_id, record), mode=mode,
                          stage="authoring", chapter=args[1]):
        return _author_window(*args, **kwargs)


def _expire_terminal_job(job_id: str, updated_at: float) -> None:
    """Release a finished result even when no subsequent requests arrive."""
    with _JOBS_LOCK:
        job = _INGEST_JOBS.get(job_id)
        if (job and job["status"] in {"completed", "failed"}
                and job["updated_at"] == updated_at):
            del _INGEST_JOBS[job_id]


def _expire_jobs():
    cutoff = time.time() - JOB_TTL_SECONDS
    for jid, job in list(_INGEST_JOBS.items()):
        if job["status"] in {"completed", "failed"} and job["updated_at"] < cutoff:
            del _INGEST_JOBS[jid]


def forget_ingest_campaign(campaign_id: str) -> None:
    with _JOBS_LOCK:
        for jid, job in list(_INGEST_JOBS.items()):
            if job.get("campaign_id") == campaign_id:
                del _INGEST_JOBS[jid]


def get_ingest_job(job_id: str, lang: str | None = None) -> dict[str, Any] | None:
    with _JOBS_LOCK:
        _expire_jobs()
        job = _INGEST_JOBS.get(job_id)
        if not job:
            return None
        effective = normalize_lang(lang or job["content_lang"])
        return {
            k: v[1 if effective == "en" else 0] if isinstance(v, tuple) else deepcopy(v)
            for k, v in job.items()
        }


def _count_en(count: int, noun: str) -> str:
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"


def start_ingest_job(
    app: Any,
    *,
    files_payload: list[tuple[str, bytes]],
    faction_id: str,
    course_title: str | None = None,
    lang: str = "zh",
    delete_token_hash: str | None = None,
    request_limit: int | None = None,
) -> str:
    lang = normalize_lang(lang)
    job_id = f"ing-{uuid4().hex[:12]}"
    default_title = (course_title or "").strip() or Path(files_payload[0][0]).stem
    budget = RequestBudget(96 if request_limit is None else request_limit)
    with _JOBS_LOCK:
        _expire_jobs()
        _INGEST_JOBS[job_id] = {
            "job_id": job_id,
            "status": "running",
            "stage": "parsing",
            "stage_index": 1,
            "percent": 4,
            "message": (f"正在读取 {len(files_payload)} 份课程资料。", f"Reading {_count_en(len(files_payload), 'course file')}."),
            "content_lang": lang,
            "course_title": default_title,
            "faction_id": faction_id,
            "detected_genre": ("识别中", "Identifying"),
            "pages_parsed": 0,
            "chapters_total": 0,
            "chapters_done": 0,
            "nodes_extracted": 0,
            "questions_authored": 0,
            "campaign_id": f"nm-{uuid4().hex[:12]}",
            "campaign": None,
            "error": None,
            "usage": budget.snapshot(),
            "tool_calls": [], "activity_events": [], "warnings": [], "omissions": [],
            "authoring_profile": authoring_profile(faction_id),
            "created_at": time.time(),
            "updated_at": time.time(),
        }

    t = threading.Thread(
        target=_run_ingest_worker,
        args=(app, job_id, files_payload, faction_id, default_title, lang, delete_token_hash, budget),
        daemon=True,
        name=f"noesis-ingest-{job_id}",
    )
    t.start()
    return job_id


class CourseImportError(Exception):
    messages = {
        "source": ("资料中没有可读取的内容。请检查文件后重试。", "The file contains no readable material. Check the file and try again."),
        "model": ("生成服务暂时不可用。请稍后重试，或检查课程模型配置。", "The course model is unavailable. Check its configuration or retry the import."),
        "language": ("模型返回的讲解与所选语言不一致或内容不全。请重新导入。", "The model returned incomplete lessons or used a different language. Please retry the import."),
        "questions": ("模型未生成完整的单项选择题。请重新导入。", "The model returned incomplete multiple-choice questions. Please retry the import."),
        "review": ("通过审核的内容不足以组成章节。请补充更清晰的资料后重试。", "Too little content passed review to build a chapter. Add clearer source material and retry."),
        "save": ("保存课程时遇到问题，请重新导入。", "The course could not be saved. Please retry the import."),
    }

    def __init__(self, code: str):
        self.copy = self.messages[code]
        super().__init__(self.copy[1])


def _offline_glossary(win_idx: int, units: list[dict], lang: str) -> dict:
    """Without a model, use only explicit term/definition pairs in the selected language."""
    entries: dict[str, tuple[str, str, str]] = {}
    for unit in units:
        for line in (unit.get("text") or "").splitlines():
            m = re.fullmatch(r"\s*([^:：\n]{1,65})\s*[:：]\s*(.{12,450})", line)
            if not m:
                continue
            term, definition = (v.strip() for v in m.groups())
            if course_language.matches_language(term, lang, label=True) and course_language.matches_language(definition, lang):
                entries.setdefault(term, (definition, unit["label"], unit["source_id"]))
    # Four distinct definitions provide real distractors for both directions of recall.
    distinct = {}
    for term, (definition, source, source_id) in entries.items():
        distinct.setdefault(definition.casefold(), (term, definition, source, source_id))
    rows = list(distinct.values())[:7]
    if len(rows) < 4:
        raise CourseImportError("model")
    en = lang == "en"
    nodes = []
    for i, (term, meaning, source, source_id) in enumerate(rows):
        others = [r for j, r in enumerate(rows) if j != i][:3]
        manual = {
            "intuition": meaning, "core": meaning,
            "example": f"Compare with {others[0][0]}: {others[0][1]}" if en else f"对照概念「{others[0][0]}」：{others[0][1]}",
            "pitfall": f"Compare the defining features of {term} and {others[0][0]}." if en else f"注意区分「{term}」和「{others[0][0]}」的定义。",
            "source": source,
        }
        base = {"correct": 0, "hint": manual["pitfall"], "explanation": meaning}
        nodes.append({
            "topic": term, "facility_name": term, "manual": manual,
            "source_refs": [{"source_id": source_id, "quote": meaning, "kind": "text"}],
            "questions": [
                {**base, "prompt": f"Which definition best describes {term}?" if en else f"哪一项准确描述了「{term}」？",
                 "options": [meaning, *[r[1] for r in others]], "difficulty": "easy"},
                {**base, "prompt": f"Which term fits this definition? {meaning}" if en else f"这一定义对应哪个概念？{meaning}",
                 "options": [term, *[r[0] for r in others]], "difficulty": "medium"},
            ],
        })
    return {"chapter_name": f"Course glossary {win_idx}" if en else f"课程术语 {win_idx}",
            "discipline": "Course glossary" if en else "课程术语", "nodes": nodes}


def _author_window(cfg: dict | None, index: int, total: int, units: list[dict], genre: tuple[str, str], lang: str,
                   *, profile: dict | None = None, budget: RequestBudget | None = None) -> dict:
    profile = profile or authoring_profile("lumina")
    if cfg is None:
        images = sum(len(u.get("images", [])) for u in units)
        activity.skipped("analyze_course_figure", "offline_image_not_analyzed" if images else "no_images", chapter=index)
        with activity.Span("build_source_glossary", chapter=index, input={"sources": len(units)}) as span:
            chapter = _offline_glossary(index, units, lang)
            span.summary.update(node_count=len(chapter["nodes"]),
                                question_count=sum(len(n["questions"]) for n in chapter["nodes"]))
        used = {ref["source_id"] for n in chapter["nodes"] for ref in n["source_refs"]}
        # A local glossary has no model context budget. Its manifest must cover the actual quoted units.
        records = {u["source_id"]: {**{k: u[k] for k in ("source_id", "label", "filename", "page", "sha256")},
                                   "text": u.get("text", ""), "kind": "text"}
                   for u in units if u["source_id"] in used}
        for node in chapter["nodes"]:
            if not check_source_refs(node["source_refs"], records):
                raise CourseImportError("source")
        omitted = [{"scope": "source", "source_id": img["source_id"], "label": img["label"],
                    "reason": "offline_image_not_analyzed"} for u in units for img in u.get("images", [])]
        chapter["_metadata"] = {"source_manifest": source_manifest(records), "omissions": omitted,
            "tool_calls": [{"name": "read_course_sources", "origin": "host", "status": "ok", "duration_ms": 0,
                            "chapter": index, "repair_round": 0},
                           {"name": "build_source_glossary", "origin": "host", "status": "ok", "duration_ms": 0,
                            "chapter": index, "repair_round": 0}],
            "review_summary": {"nodes_accepted": len(chapter["nodes"]),
                               "questions_accepted": sum(len(n["questions"]) for n in chapter["nodes"]),
                               "repair_rounds": 0, "issue_codes": [], "status": "rule_checked"}}
        return chapter
    return CourseAgent(cfg, budget or RequestBudget(), index, units, profile, lang).run()


def _read_error_message(filename: str, reason: str) -> tuple[str, str]:
    if "密码" in reason:
        english = "Use an unlocked file without macros."
    elif "上限" in reason:
        english = "Split the file into smaller sections and upload them again."
    elif "为空" in reason:
        english = "The file is empty."
    elif "未找到" in reason or "有效页面" in reason:
        english = "No readable course material was found."
    else:
        english = "Check that the file opens correctly and matches its extension."
    return reason, f"Could not read {filename}. {english}"


def _run_ingest_worker(app: Any, job_id: str, files_payload: list[tuple[str, bytes]],
                       faction_id: str, course_title: str, lang: str,
                       delete_token_hash: str | None = None, budget: RequestBudget | None = None) -> None:
    with activity.context(lambda record: _record_activity(job_id, record),
                          mode=getattr(app.state, "mode", "offline"), stage="parsing"):
        _run_ingest_worker_inner(app, job_id, files_payload, faction_id, course_title,
                                 lang, delete_token_hash, budget)


def _run_ingest_worker_inner(app, job_id, files_payload, faction_id, course_title,
                              lang, delete_token_hash=None, budget=None):
    budget = budget or RequestBudget()
    profile = authoring_profile(faction_id)
    metadata = {"generation_mode": "model" if getattr(app.state, "mode", "offline") == "live" else "offline",
                "review_status": None,
                "authoring_profile": profile, "warnings": [], "omissions": [], "tool_calls": [],
                "source_manifest": [], "review_summary": {}}
    try:
        # Resolve once per task, and only after an explicit live mode choice.
        cfg = resolve_llm_config() if metadata["generation_mode"] == "model" else None
        if metadata["generation_mode"] == "model" and cfg is None:
            raise CourseImportError("model")
        if cfg is None:
            metadata["warnings"].append("本地模式仅提供原文术语练习，未执行模型审核或按学派定制教学。" if lang == "zh" else
                                         "Local mode provides source glossary practice without model review or profile-specific teaching.")
        all_units = []
        for i, (filename, raw) in enumerate(files_payload, start=1):
            count = len(files_payload)
            _update_job(job_id, percent=4 + 14 * (i - 1) // count,
                        message=(f"正在读取第 {i}/{count} 份文件：{filename}", f"Reading file {i}/{count}: {filename}"))
            try:
                with activity.Span("parse_course_files", input={"files": 1}) as span:
                    parsed = parse_document_pages(filename, raw, lang)
                    span.summary["pages"] = len(parsed)
            except Exception as exc:
                zh = str(exc) if isinstance(exc, MaterialError) else f"无法读取《{filename}》，请检查文件格式。"
                failure = _read_error_message(filename, zh)
                _update_job(job_id, status="failed", stage="failed", error=failure, message=failure,
                            usage=budget.snapshot(), **metadata)
                return
            all_units.extend(parsed)
            for unit in parsed:
                metadata["omissions"].extend(unit.get("parse_omission_details", []))
                for reason in sorted(set(unit.get("parse_omissions", []))):
                    metadata["omissions"].append({"scope": "source", "label": unit["label"],
                                                  "source_id": unit["source_id"], "reason": reason})

        with activity.Span("map_course_units", stage="mapping", input={"pages": len(all_units)}) as span:
            windows = group_into_chapter_windows(all_units)
            span.summary["chapters_requested"] = len(windows)
        total = len(windows)
        if not total:
            raise CourseImportError("source")
        genre = detect_material_genre([name for name, _ in files_payload], all_units)
        en_genre = course_language.GENRES_EN[genre[0]]
        _update_job(job_id, stage="mapping", stage_index=2, percent=20, pages_parsed=len(all_units),
                    chapters_total=total, chapters_requested=total, detected_genre=(genre[0], en_genre[0]),
                    message=(f"已读取 {len(all_units)} 页或节，正在整理 {total} 个单元。",
                             f"Read {len(all_units)} pages or sections across {_count_en(total, 'unit')}."),
                    **metadata)
        survivors = {}
        summaries = []
        # Each provider reserves its real HTTP attempts atomically from this shared budget.
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(3, total)) as pool:
            pending = {pool.submit(_observed_window, job_id, "live" if cfg else "offline", cfg, i, total, window,
                                   en_genre if lang == "en" else genre, lang,
                                   profile=profile, budget=budget): i
                       for i, window in enumerate(windows, start=1)}
            for done, future in enumerate(concurrent.futures.as_completed(pending), start=1):
                original_index = pending[future]
                try:
                    chapter = future.result()
                    chapter_meta = chapter.pop("_metadata", {})
                    for key in ("tool_calls", "source_manifest", "omissions"):
                        metadata[key].extend(chapter_meta.get(key, []))
                    summaries.append(chapter_meta.get("review_summary", {}))
                    if len(chapter.get("nodes", [])) >= 2:
                        survivors[original_index] = chapter
                    else:
                        metadata["omissions"].append({"scope": "chapter", "label": str(original_index),
                                                      "reason": "insufficient_reviewed_nodes"})
                except CourseImportError:
                    metadata["omissions"].append({"scope": "chapter", "label": str(original_index),
                                                  "reason": "insufficient_local_source_pairs"})
                except Exception:
                    # Neither source text nor arbitrary provider exceptions enter diagnostics.
                    metadata["omissions"].append({"scope": "chapter", "label": str(original_index),
                                                  "reason": "chapter_processing_failed"})
                _update_job(job_id, stage="authoring", stage_index=3, percent=20 + 70 * done // total,
                            chapters_done=done, usage=budget.snapshot(), **metadata,
                            message=(f"已核查 {done}/{total} 个单元，其中 {len(survivors)} 个可发布。",
                                     f"Checked {done}/{total} units; {len(survivors)} can be published."))
        counts = ("nodes_reviewed", "questions_reviewed", "nodes_accepted", "questions_accepted",
                  "nodes_rejected", "questions_rejected", "repair_rounds")
        metadata["review_summary"] = {key: sum(s.get(key, 0) for s in summaries) for key in counts}
        if survivors:
            metadata["review_status"] = "passed" if cfg is not None else "rule_checked"
        metadata["review_summary"].update(
            issue_codes=sorted({c for summary in summaries for c in summary.get("issue_codes", [])}),
            status=metadata["review_status"] if survivors else "failed")
        if metadata["omissions"]:
            metadata["warnings"].append("部分资料或题目未通过检查，已从课程中省略。请查看导入记录。" if lang == "zh"
                                         else "Some source content or questions were omitted. Check the import record.")
        if not survivors:
            raise CourseImportError("model" if cfg is None else "review")
        # Filter BEFORE assigning IDs and dependencies. Original source IDs and page locators remain stable.
        compiled = [_assign_chapter_layout(i, len(survivors), survivors[original], lang)
                    for i, original in enumerate(sorted(survivors), start=1)]
        node_count = sum(len(ch["nodes"]) for ch in compiled)
        question_count = sum(len(n["questions"]) for ch in compiled for n in ch["nodes"])
        _update_job(job_id, stage="compiling", stage_index=4, percent=94,
                    message=("正在保存已通过检查的课程。", "Saving the reviewed course."))
        campaign_id = (get_ingest_job(job_id) or {}).get("campaign_id") or f"nm-{uuid4().hex[:12]}"
        state = create_campaign(faction_id=faction_id, chapters=compiled, course_title=course_title,
                                course_source="uploaded", material_ids=[], content_lang=lang)
        state.update(campaign_id=campaign_id, lang=lang, **metadata)
        state["activity_events"] = (get_ingest_job(job_id) or {}).get("activity_events", [])
        with activity.Span("save_course", stage="compiling") as span:
            with connection(app, write=True) as conn:
                store_campaign(conn, campaign_id, state, delete_token_hash=delete_token_hash)
                if app.state.noesis_dev:
                    from .noesis_dev import register_save
                    register_save(conn, campaign_id, state)
            final_view = build_campaign_view(campaign_id, state)
            final_nodes = [node for chapter in final_view["chapters"] for node in chapter["nodes"]]
            span.summary.update(chapters_requested=total, chapters_published=len(final_view["chapters"]),
                                nodes_published=len(final_nodes), questions_published=sum(len(n["questions"]) for n in final_nodes))
        state["activity_events"] = (get_ingest_job(job_id) or {}).get("activity_events", [])
        _persist_activity(app, campaign_id, state["activity_events"])
        view = build_campaign_view(campaign_id, state)
        _update_job(job_id, status="completed", stage="completed", stage_index=4, percent=100,
                    campaign_id=campaign_id, campaign=view, chapters_total=len(compiled),
                    nodes_extracted=node_count, questions_authored=question_count,
                    usage=budget.snapshot(), **metadata,
                    message=(f"已导入 {len(compiled)} 个星域，共 {node_count} 个知识点、{question_count} 道题。",
                             f"Imported {_count_en(len(compiled), 'sector')} with {_count_en(node_count, 'topic')} and {_count_en(question_count, 'question')}."))
    except Exception as exc:
        failure = exc.copy if isinstance(exc, CourseImportError) else CourseImportError.messages["save"]
        _update_job(job_id, status="failed", stage="failed", error=failure, message=failure,
                    usage=budget.snapshot(), **metadata)
def _persist_activity(app, campaign_id, events):
    """Telemetry persistence cannot roll back an already saved course or overwrite gameplay."""
    try:
        with connection(app, write=True) as conn:
            row = conn.execute("SELECT state_json FROM noesis_campaigns WHERE id=?", (campaign_id,)).fetchone()
            if row is not None:
                saved = json.loads(row["state_json"])
                saved["activity_events"] = activity.public_events(events)
                conn.execute("UPDATE noesis_campaigns SET state_json=? WHERE id=?", (json.dumps(saved, ensure_ascii=False), campaign_id))
    except Exception:
        pass
