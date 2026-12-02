"""Universal LLM-powered multi-discipline course ingestion & real-time progress compiler for NOESIS MATRIX."""

from __future__ import annotations

import base64
import concurrent.futures
import hashlib
import io
import json
import math
import os
import random
import re
import subprocess
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any
from uuid import uuid4

from PIL import Image, ImageOps

from ..db import connection
from ..material_processing import MaterialError, validate_office_archive
from ..office_math import paragraph_text
from .noesis_catalog import ARCHETYPES
from .noesis_engine import build_campaign_view, create_campaign

# In-memory real-time progress registry (thread-safe) for responsive progress-bar polling
_JOBS_LOCK = threading.Lock()
_INGEST_JOBS: dict[str, dict[str, Any]] = {}

SUPPORTED_SUFFIXES = {".pdf", ".pptx", ".docx", ".txt", ".md", ".png", ".jpg", ".jpeg", ".webp"}
MAX_UPLOAD_FILE_BYTES = 96 * 1024 * 1024
MAX_INGEST_PAGES = 600
MAX_SCANNED_RENDERS_PER_DOC = 16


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

    if re.search(r"教案|教学设计|课时分配|教学目标|学情分析|板书设计|教学反思|导入新课", joined_names + "\n" + sample_text):
        return "课程教案", "自动剥离课时/板书等教务外壳，直取本课核心学科知识"
    if re.search(r"试题册|习题集|刷题|题库|练习册|workbook|problem\s*set", joined_names + "\n" + sample_text, re.I):
        return "专项试题册", "自动聚类零散习题为母题模型，提炼通法公式与高频陷阱"
    if re.search(r"试卷|期末考试|期中考试|真题|模拟卷|闭卷|密封线内|单项选择题.*分\)", joined_names + "\n" + sample_text):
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


def _dpapi_lmuai_key() -> str:
    """Read local DPAPI-protected LMUAI key on Windows dev machine if configured."""
    if os.name != "nt":
        return ""
    local_app = os.environ.get("LOCALAPPDATA", "")
    if not local_app:
        return ""
    dpapi_file = Path(local_app) / "AIE1903-Gemini" / "lmuai.dpapi"
    if not dpapi_file.is_file():
        return ""
    try:
        ps_cmd = (
            "$f = Join-Path $env:LOCALAPPDATA 'AIE1903-Gemini/lmuai.dpapi'; "
            "$s = ConvertTo-SecureString ([IO.File]::ReadAllText($f).Trim()); "
            "[Net.NetworkCredential]::new('', $s).Password"
        )
        return subprocess.check_output(
            ["pwsh", "-NoProfile", "-Command", ps_cmd],
            text=True,
            timeout=6,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:
        return ""


_CACHED_DPAPI_KEY: str | None = None


def resolve_llm_config() -> dict[str, str] | None:
    """Resolve the best available OpenAI-compatible LLM endpoint for course extraction."""
    global _CACHED_DPAPI_KEY

    # 1. Explicit Noesis / Generic OpenAI-compatible env
    explicit_key = os.getenv("NOESIS_LLM_API_KEY") or os.getenv("LLM_API_KEY")
    if explicit_key:
        return {
            "provider": "custom",
            "base_url": os.getenv("NOESIS_LLM_BASE_URL") or os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
            "api_key": explicit_key,
            "model": os.getenv("NOESIS_LLM_MODEL") or os.getenv("LLM_TEXT_MODEL", "gpt-4o-mini"),
            "vision_model": os.getenv("LLM_VISION_MODEL", "gpt-4o"),
        }

    # 2. LMUAI env or local Windows DPAPI key (fast, high-accuracy multimodal Gemini 3.5 Flash / Claude)
    lmu_key = os.getenv("LMUAI_API_KEY", "").strip()
    if not lmu_key:
        if _CACHED_DPAPI_KEY is None:
            _CACHED_DPAPI_KEY = _dpapi_lmuai_key()
        lmu_key = _CACHED_DPAPI_KEY or ""
    if lmu_key:
        return {
            "provider": "lmuai",
            "base_url": os.getenv("LMUAI_BASE_URL", "https://api.lmuai.ai/v1").rstrip("/"),
            "api_key": lmu_key,
            "model": os.getenv("NOESIS_LMUAI_MODEL", "claude-haiku-4-5"),
            "fallback_model": "gemini-3.5-flash",
            "vision_model": "claude-haiku-4-5",
        }

    # 3. Alibaba Bailian DashScope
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


_CLOSING_QUOTE_RE = re.compile(r'^\s*(?::|,\s*(?:"|\{|\[|\}|\]|-?\d|true\b|false\b|null\b)|\}|\])')
_LATEX_CTRL_RE = re.compile(
    r"^(?:frac|forall|theta|text|times|tau|tilde|beta|bar|begin|bf|binom|nabla|neq|nu|not|rho|rightarrow|right)"
)


def _loads_resilient_llm_json(raw_text: str) -> dict[str, Any]:
    """Parse LLM JSON reliably even when prose contains unescaped inner quotes or raw LaTeX backslashes."""
    text = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw_text, flags=re.I).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        text = text[start : end + 1]

    out: list[str] = []
    in_str = False
    inner_quote_open = False
    n = len(text)
    i = 0
    while i < n:
        ch = text[i]
        if not in_str:
            out.append(ch)
            if ch == '"':
                in_str = True
                inner_quote_open = False
            i += 1
            continue

        if ch == "\\":
            if i + 1 >= n:
                out.append("\\\\")
                i += 1
                continue
            nxt = text[i + 1]
            if nxt in ('"', "\\", "/"):
                out.append("\\" + nxt)
                i += 2
                continue
            if nxt == "u" and i + 5 < n and all(c in "0123456789abcdefABCDEF" for c in text[i + 2 : i + 6]):
                out.append(text[i : i + 6])
                i += 6
                continue
            if nxt in ("f", "t", "b", "n", "r") and _LATEX_CTRL_RE.match(text[i + 1 : i + 14]):
                out.append("\\\\" + nxt)
                i += 2
                continue
            if nxt in ("n", "r", "t", "b", "f"):
                out.append("\\" + nxt)
                i += 2
                continue
            out.append("\\\\" + nxt)
            i += 2
            continue

        if ch == "\n":
            out.append("\\n")
            i += 1
            continue
        if ch == "\r":
            i += 1
            continue

        if ch == '"':
            if _CLOSING_QUOTE_RE.match(text[i + 1 : i + 45]):
                in_str = False
                inner_quote_open = False
                out.append('"')
            else:
                out.append("“" if not inner_quote_open else "”")
                inner_quote_open = not inner_quote_open
            i += 1
            continue

        out.append(ch)
        i += 1

    cleaned = re.sub(r",(\s*[}\]])", r"\1", "".join(out))
    parsed = json.loads(cleaned)
    if not isinstance(parsed, dict):
        raise ValueError("Top-level JSON is not an object")
    return parsed


def _call_llm_json(cfg: dict[str, str], system: str, user_content: str | list[dict[str, Any]], *, max_tokens: int = 8192) -> dict[str, Any]:
    """Call OpenAI-compatible chat completions and parse JSON reliably with retry & fallback."""
    models_to_try = [cfg["vision_model"] if isinstance(user_content, list) else cfg["model"]]
    if cfg.get("fallback_model") and cfg["fallback_model"] not in models_to_try:
        models_to_try.append(cfg["fallback_model"])

    last_err: Exception | None = None
    for model_name in models_to_try:
        is_gemini = "gemini" in model_name.lower()
        eff_tokens = max(max_tokens, 12000) if is_gemini else max_tokens
        for attempt in range(2):
            payload: dict[str, Any] = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user_content},
                ],
                "temperature": 0.2,
                "max_tokens": eff_tokens,
            }
            if is_gemini:
                payload["reasoning_effort"] = "low"
            if cfg.get("provider") == "dashscope" and isinstance(user_content, str):
                payload["enable_thinking"] = False

            req = urllib.request.Request(
                f"{cfg['base_url']}/chat/completions",
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={
                    "Authorization": f"Bearer {cfg['api_key']}",
                    "Content-Type": "application/json; charset=utf-8",
                    "User-Agent": "NoesisMatrix-Ingest/2.0",
                },
            )
            try:
                with urllib.request.urlopen(req, timeout=85) as resp:
                    raw = json.loads(resp.read().decode("utf-8", errors="replace"))
                text = raw["choices"][0]["message"]["content"]
                if isinstance(text, list):
                    text = "\n".join(p.get("text", "") for p in text if isinstance(p, dict))
                return _loads_resilient_llm_json(str(text))
            except Exception as exc:
                last_err = exc
                time.sleep(1.0 * (attempt + 1))
    raise RuntimeError(f"大模型知识提取调用未成功：{last_err}")


# ==============================================================================
# Stage 1: Universal Multi-Format Document Reader (PDF up to 200p, PPTX, DOCX, TXT/MD, Images)
# ==============================================================================

def _encode_image_jpeg(raw_bytes: bytes, max_side: int = 1400) -> str:
    with Image.open(io.BytesIO(raw_bytes)) as im:
        oriented = ImageOps.exif_transpose(im).convert("RGBA")
        oriented.thumbnail((max_side, max_side))
        bg = Image.new("RGB", oriented.size, "white")
        bg.paste(oriented, mask=oriented.getchannel("A"))
        buf = io.BytesIO()
        bg.save(buf, format="JPEG", quality=85)
        return base64.b64encode(buf.getvalue()).decode("ascii")


def parse_document_pages(filename: str, raw_bytes: bytes) -> list[dict[str, Any]]:
    """Return ordered page/section units: [{ label, page, text, image_b64? }]. Never rejects exams or large slide decks."""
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
                units.append({"label": f"{filename} 第 {idx} 节", "page": idx, "text": "\n\n".join(buf)})
                idx += 1
                buf, buf_len = [], 0
            buf.append(p)
            buf_len += len(p)
        if buf:
            units.append({"label": f"{filename} 第 {idx} 节", "page": idx, "text": "\n\n".join(buf)})
        return units

    if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
        b64 = _encode_image_jpeg(raw_bytes)
        return [{"label": f"{filename} 图示页", "page": 1, "text": f"[图像资料：{filename}]", "image_b64": b64}]

    if suffix == ".pdf":
        import pymupdf

        raw_units: list[dict[str, Any]] = []
        scanned_renders = 0
        with pymupdf.open(stream=raw_bytes, filetype="pdf") as doc:
            if doc.needs_pass:
                raise MaterialError(f"PDF《{filename}》受密码保护，请上传无密码版本。")
            total = min(len(doc), MAX_INGEST_PAGES)
            scan_stride = max(1, total // MAX_SCANNED_RENDERS_PER_DOC)
            for pno in range(1, total + 1):
                page = doc[pno - 1]
                blocks = []
                for blk in page.get_text("blocks", flags=pymupdf.TEXTFLAGS_BLOCKS & ~pymupdf.TEXT_PRESERVE_IMAGES):
                    if blk[6] == 0:
                        t = blk[4].strip()
                        if t and not re.fullmatch(r"[\d\s/第页—\-]+", t):
                            blocks.append(t)
                page_text = "\n".join(blocks).strip()
                item: dict[str, Any] = {
                    "label": f"{filename} 第 {pno} 页",
                    "page": pno,
                    "text": page_text,
                }
                if len(page_text) < 25 and scanned_renders < MAX_SCANNED_RENDERS_PER_DOC and ((pno - 1) % scan_stride == 0):
                    long_side = max(page.rect.width, page.rect.height, 1.0)
                    zoom = min(1.8, 1300.0 / long_side)
                    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csRGB, alpha=False)
                    item["image_b64"] = _encode_image_jpeg(pix.tobytes("png"))
                    scanned_renders += 1
                if page_text or item.get("image_b64"):
                    raw_units.append(item)
        # Filter pure ISBN/TOC boilerplate pages when substantive pages exist
        filtered = [u for u in raw_units if u.get("image_b64") or not _is_boilerplate_text(u.get("text") or "")]
        units = filtered if len(filtered) >= 2 else raw_units
        if not units:
            raise MaterialError(f"未能从《{filename}》读取到有效页面内容。")
        return units

    # Office archives (.pptx / .docx)
    validate_office_archive(io.BytesIO(raw_bytes), suffix)

    if suffix == ".pptx":
        from pptx import Presentation
        from pptx.enum.shapes import MSO_SHAPE_TYPE

        prs = Presentation(io.BytesIO(raw_bytes))
        for s_idx, slide in enumerate(prs.slides, start=1):
            if s_idx > MAX_INGEST_PAGES:
                break
            lines: list[str] = []
            slide_img: str | None = None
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
                elif shape.shape_type == MSO_SHAPE_TYPE.PICTURE and slide_img is None:
                    try:
                        slide_img = _encode_image_jpeg(shape.image.blob, max_side=1100)
                    except Exception:
                        pass
            joined = "\n".join(lines).strip()
            if joined or slide_img:
                u: dict[str, Any] = {"label": f"{filename} 第 {s_idx} 页幻灯片", "page": s_idx, "text": joined}
                if not joined and slide_img:
                    u["image_b64"] = slide_img
                units.append(u)
        if not units:
            raise MaterialError(f"PPTX《{filename}》中未找到可读取内容。")
        return units

    if suffix == ".docx":
        import docx
        from docx.table import Table
        from docx.text.paragraph import Paragraph

        doc = docx.Document(io.BytesIO(raw_bytes))
        chunks: list[str] = []
        cur_len = 0
        sec_idx = 1
        for child in doc.element.body.iterchildren():
            tag = child.tag.rsplit("}", 1)[-1]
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
            if not line:
                continue
            if chunks and cur_len + len(line) > 2200:
                units.append({"label": f"{filename} 第 {sec_idx} 节", "page": sec_idx, "text": "\n".join(chunks)})
                sec_idx += 1
                chunks, cur_len = [], 0
            chunks.append(line)
            cur_len += len(line)
        if chunks:
            units.append({"label": f"{filename} 第 {sec_idx} 节", "page": sec_idx, "text": "\n".join(chunks)})
        if not units:
            raise MaterialError(f"DOCX《{filename}》中未找到正文内容。")
        return units

    raise MaterialError("无法解析该文件。")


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


# ==============================================================================
# Stage 2 & 3 Prompts: Deep Cross-Discipline Knowledge Extraction + Quiz Authoring
# ==============================================================================

_EXTRACT_SYSTEM = r"""你是顶尖大学跨学科教学设计师，正在将任意学科、任意体裁的学习资料（涵盖：**教材、课件PPT、讲义、教师教案、学生笔记、考场试卷、专项试题册**）转化为学习策略 RPG《智域矩阵》的章节知识节点。
严格遵守以下原则：
1. 【全学科深度兼容】：无论是物理/数学/土木/机械/化学（重公式推导、量纲单位与成立前提）、计算机/AI（重算法机制、复杂度与工程边界）、临床医学/生物学（重病理生理机制、临床表现与鉴别诊断），还是历史/法学/经济学/文学/学术外语（重核心论点、制度逻辑、史料证据与语境辨析），都必须提炼出最准确、高含金量的学科核心干货。
2. 【七大资料体裁精准适配（绝不报错或偏题）】：
   - **教案 / 教学设计**：严禁将“教学目标、学情分析、课时分配、导入新课、小组讨论、板书设计、教学反思”等教务流程词作为知识节点！必须穿透教案外壳，提炼本课真正传授的**学科实质概念、定理或方法**。
   - **试卷（含无答案闭卷/真题/模拟卷）**：绝不因没有标准答案而放弃！必须从考题出发，逆向还原其考察的底层核心定理、判别法则、临床指南或学科概念，先在四段式秘籍中把原理彻底讲透。
   - **试题册 / 刷题集 / 题库**：严禁机械把“第1题、第2题”当成节点名！必须将同类习题聚类升华为**核心母题模型与解题通法**（讲清题型识别特征、核心公式与高频设坑点）。
   - **学生笔记 / 课堂速记 / 手写图示**：将碎片化口语缩写、箭头速记、口诀还原补全为权威严谨的定义、完整成立前提与规范推导。
   - **课件 PPT / 扫描图示**：将简短提纲词或英文幻灯片扩充为前因后果完整的零基础中文精讲；若存在 PDF 数学字体编码残缺（如 `𝑥!=x_m`、`𝜔"=\omega^2`、`1/2𝑘𝑥#` 等），结合专业常识还原为 100% 规范的 LaTeX 公式（行内用 `\(...\)`，独立用 `\[...\]`）！
   - **教材 / 长篇讲义**：去芜存菁，过滤出版前言、目录与致谢，按学科逻辑主线提炼核心概念群。
3. 【零基础可预习的四段式秘籍】：每个知识节点必须让零基础学习者只看秘籍就能彻底读懂并做对后面的题：
   - `intuition`（白话直觉，50~110字）：用零术语的生活类比或直觉图像一针见血讲清“它是什么、解决什么问题”。
   - `core`（核心拆解，70~165字）：严谨给出核心公式（说明每个符号含义、单位与成立前提！）或机制步骤链/鉴别要点。所有数学符号与公式必须包裹在 `\(...\)` 中。
   - `example`（具体正例，40~105字）：给出 1 个具体可感的数值算例、代码实例、典型病例或史料/文本实例。
   - `pitfall`（避坑边界，40~105字）：指出最常犯的 1 个典型考场误区或公式失效边界。
   - `source`（原文溯源）：指明来自输入中的哪一页/哪一节/哪类题型及核心依据摘要。
4. 【禁止滥用间隔号与内部英文引号】：除外国人名译名外，不要使用“·”作为分隔符；JSON 字符串值内部如需强调词语，一律用『...』或「...」，禁止出现未转义的英文双引号！
5. 【同步编写自足实战考题】：为每个节点同步编写 2 道高质量四选一单选题（`questions` 数组：1 道概念/机制辨析，1 道计算/案例/边界应用）。题干条件必须完全自足（严禁“如图所示/见上表”），保证零基础读者读完该节点秘籍即可推理求解。
6. 只输出合法 JSON 对象，格式严格如下：
{
  "chapter_name": "简短有力的章节标题（4~12字，不含间隔号）",
  "subtitle": "本章核心内容一句话副标题（10~24字）",
  "discipline": "所属学科领域（如：大学物理 / 计算机科学 / 临床医学 / 宏观经济学 / 有机化学 / 民法学）",
  "nodes": [
    {
      "topic": "知识点准确学术名称（4~16字）",
      "facility_name": "科幻建筑风格节点名（4~8字，如：简谐振子信标 / 动量守恒靶场）",
      "archetype": "概念与辨析型 | 公式与定理型 | 机制与流程型 | 因果与鉴别型 | 文本与阐释型（五选一）",
      "manual": {
        "intuition": "...",
        "core": "...",
        "example": "...",
        "pitfall": "...",
        "source": "..."
      },
      "questions": [
        {
          "difficulty": "easy",
          "prompt": "题干完整描述...",
          "options": ["选项1（不带A.前缀）", "选项2", "选项3", "选项4"],
          "correct": 0,
          "hint": "一步式解题提示...",
          "explanation": "清晰推导解析..."
        },
        {
          "difficulty": "medium",
          "prompt": "第2道实战应用或边界计算题...",
          "options": ["选项1", "选项2", "选项3", "选项4"],
          "correct": 1,
          "hint": "一步式提示...",
          "explanation": "清晰推导解析..."
        }
      ]
    }
  ]
}
根据本单元内容丰富度，提炼 4 到 5 个互不重复、覆盖本单元核心脉络的知识节点（排除封面、目录、教师姓名、考场纪律等行政信息）。"""

_QUIZ_SYSTEM = r"""你是严谨的大学命题专家。请根据给定的章节知识节点及其四段式预习秘籍，为每个节点编写 2 道高质量、区分度强的四选一单选题（1 道侧重概念理解或机制辨析，1 道侧重公式计算、案例应用或易错边界判断）。
严格遵守：
1. 【题干条件完全自足】：计算题必须给齐所有已知量、数值、方向与单位；案例/历史/文学题必须在题干内给出具体情境或引文片段。绝不允许出现“如图所示”“见上表”“根据课文第X段”等缺失上下文的表述！
2. 【只读秘籍即可求解】：确保零基础学生读完该节点的四段式秘籍后，结合题干条件就能严密推理出唯一正确答案。
3. 【科学干扰项】：3 个错误选项必须对应真实的常见概念混淆、漏条件、正负号错误或量纲错误，严禁凑数选项。
4. 【公式规范】：所有数学变量、上下标、分式、根号、化学式必须包裹在平衡的 `\(...\)` 中（JSON 字符串内注意反斜杠转义为 `\\(` 和 `\\)`）。
5. 只输出合法 JSON 对象：
{
  "node_quizzes": [
    {
      "node_index": 0,
      "questions": [
        {
          "difficulty": "easy | medium | hard",
          "prompt": "题干完整描述...",
          "options": ["选项A内容（不带A.前缀）", "选项B内容", "选项C内容", "选项D内容"],
          "correct": 0,
          "hint": "不直接泄题的一步式解题提示...",
          "explanation": "清晰说明为什么正确答案成立、关键推导步骤是什么..."
        }
      ]
    }
  ]
}"""


def _shuffle_question_options(q: dict[str, Any], seed_str: str) -> dict[str, Any]:
    """Deterministically shuffle options so correct answers are evenly distributed across 0..3."""
    opts = [str(o).strip() for o in (q.get("options") or [])[:4]]
    while len(opts) < 4:
        opts.append(f"干扰项 {len(opts) + 1}")
    correct_idx = int(q.get("correct", 0))
    if not (0 <= correct_idx < len(opts)):
        correct_idx = 0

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
        "hint": str(q.get("hint") or "结合秘籍中的核心规律与适用条件逐步判断。").strip(),
        "explanation": str(q.get("explanation") or "对照讲义核心规律可直接得出该结论。").strip(),
    }


def _build_window_prompt_content(
    win_idx: int,
    total_wins: int,
    units: list[dict[str, Any]],
    genre_info: tuple[str, str] | None = None,
) -> str | list[dict[str, Any]]:
    genre_banner = ""
    if genre_info:
        genre_banner = f"【已识别资料体裁：{genre_info[0]} — 处理策略：{genre_info[1]}】\n"
    header = f"{genre_banner}当前为全课程第 {win_idx}/{total_wins} 单元（涵盖共 {len(units)} 页/节），内容如下：\n\n"

    budget = 16500
    text_units = [u for u in units if (u.get("text") or "").strip()]
    images: list[str] = []
    for u in units:
        if u.get("image_b64") and len(images) < 2:
            images.append(u["image_b64"])

    # Evenly sample across the entire window when a textbook/workbook chapter exceeds 16.5k chars!
    raw_entries = [f"【{u['label']}】\n{(u.get('text') or '').strip()}\n\n" for u in text_units]
    total_chars = sum(len(e) for e in raw_entries)

    if total_chars <= budget:
        selected_entries = raw_entries
    else:
        # Select up to 14 evenly-spaced representative pages/sections across [0 .. len-1]
        k = min(len(raw_entries), 14)
        per_unit_cap = max(900, budget // max(1, k))
        indices = sorted({round(i * (len(raw_entries) - 1) / max(1, k - 1)) for i in range(k)})
        selected_entries = []
        used = 0
        for idx in indices:
            u = text_units[idx]
            snippet = (u.get("text") or "").strip()[:per_unit_cap]
            entry = f"【{u['label']}】\n{snippet}\n\n"
            if used + len(entry) <= budget + 1200:
                selected_entries.append(entry)
                used += len(entry)

    joined_text = header + "".join(selected_entries)
    if not images:
        return joined_text

    multimodal: list[dict[str, Any]] = [{"type": "text", "text": joined_text}]
    for b64 in images:
        multimodal.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})
    return multimodal


def _assign_chapter_layout(ch_idx: int, total_ch: int, raw_ch: dict[str, Any], quizzes_by_idx: dict[int, list[dict[str, Any]]]) -> dict[str, Any]:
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

        arch = str(rn.get("archetype") or "概念与辨析型").strip()
        if arch not in ARCHETYPES:
            arch = "概念与辨析型"

        man = rn.get("manual") or {}
        topic = str(rn.get("topic") or f"核心概念 {idx + 1}").replace("·", " ").strip()[:48]
        fac_name = str(rn.get("facility_name") or f"{topic[:6]}信标").replace("·", " ").strip()[:24]

        raw_qs = rn.get("questions") or quizzes_by_idx.get(idx) or []
        valid_qs: list[dict[str, Any]] = []
        for q_i, q in enumerate(raw_qs):
            if q.get("prompt") and isinstance(q.get("options"), list) and len(q["options"]) >= 3:
                shuf = _shuffle_question_options(q, f"{nid}-q{q_i + 1}")
                shuf["id"] = f"{nid}-q{q_i + 1}"
                valid_qs.append(shuf)

        # Fallback safety question if LLM returned <2 questions for a node
        while len(valid_qs) < 2:
            q_num = len(valid_qs) + 1
            SibTopics = [str(x.get("topic") or "相邻知识点") for j, x in enumerate(raw_nodes) if j != idx]
            while len(SibTopics) < 3:
                SibTopics.append(f"无关干扰概念 {len(SibTopics) + 1}")
            fallback_q = _shuffle_question_options(
                {
                    "difficulty": "easy" if q_num == 1 else "medium",
                    "prompt": (
                        f"关于「{topic}」的核心机制与边界，下列说法完全正确的是？"
                        if q_num == 1
                        else f"在实际分析中应用「{topic}」时，应当重点避免下列哪一常见误区？"
                    ),
                    "options": (
                        [
                            str(man.get("core") or topic)[:140],
                            f"它与「{SibTopics[0]}」完全等价且无需任何适用前提",
                            f"只需考虑「{SibTopics[1]}」而忽略所有边界条件",
                            f"该规律仅在理想零维静态条件下偶尔成立",
                        ]
                        if q_num == 1
                        else [
                            str(man.get("pitfall") or "注意核验公式与概念的适用前提条件")[:140],
                            "无论题干条件如何变化都可以盲目套用同一常数",
                            "完全忽略量纲单位与物理/语境边界",
                            "直接跳过前置条件推导",
                        ]
                    ),
                    "correct": 0,
                    "hint": str(man.get("intuition") or "回顾四段式秘籍的核心拆解与避坑边界。")[:160],
                    "explanation": str(man.get("core") or "依据讲义核心拆解与边界说明可直接判定。")[:240],
                },
                f"{nid}-fb{q_num}",
            )
            fallback_q["id"] = f"{nid}-q{q_num}"
            valid_qs.append(fallback_q)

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
                    "intuition": str(man.get("intuition") or f"建立「{topic}」的核心直觉框架。").strip(),
                    "core": str(man.get("core") or f"掌握「{topic}」的定义、公式与关键机制。").strip(),
                    "example": str(man.get("example") or f"结合课程典型实例理解「{topic}」。").strip(),
                    "pitfall": str(man.get("pitfall") or f"注意区分「{topic}」的成立前提与易混边界。").strip(),
                    "source": str(man.get("source") or f"课程讲义 第 {ch_idx} 单元").strip(),
                },
                "questions": valid_qs,
            }
        )

    boss_cycle = ["cipher", "arbiter_boss", "architect"]
    return {
        "id": ch_id,
        "index": ch_idx,
        "code": f"SECTOR {ch_idx:02d}",
        "name": str(raw_ch.get("chapter_name") or f"第 {ch_idx} 知识星域").replace("·", " ").strip()[:28],
        "subtitle": str(raw_ch.get("subtitle") or "基于上传课程资料深度提炼的专属星域").replace("·", " ").strip()[:48],
        "discipline": str(raw_ch.get("discipline") or "跨学科课程").replace("·", " ").strip()[:24],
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
    with _JOBS_LOCK:
        if job_id in _INGEST_JOBS:
            _INGEST_JOBS[job_id].update(fields)
            _INGEST_JOBS[job_id]["updated_at"] = time.time()


def get_ingest_job(job_id: str) -> dict[str, Any] | None:
    with _JOBS_LOCK:
        job = _INGEST_JOBS.get(job_id)
        return dict(job) if job else None


def start_ingest_job(
    app: Any,
    *,
    files_payload: list[tuple[str, bytes]],
    faction_id: str,
    course_title: str | None = None,
) -> str:
    job_id = f"ing-{uuid4().hex[:12]}"
    default_title = (course_title or "").strip() or Path(files_payload[0][0]).stem
    with _JOBS_LOCK:
        _INGEST_JOBS[job_id] = {
            "job_id": job_id,
            "status": "running",
            "stage": "parsing",
            "stage_index": 1,
            "percent": 4,
            "message": f"正在解析上传的 {len(files_payload)} 份课程资料...",
            "course_title": default_title,
            "faction_id": faction_id,
            "detected_genre": "识别中",
            "pages_parsed": 0,
            "chapters_total": 0,
            "chapters_done": 0,
            "nodes_extracted": 0,
            "questions_authored": 0,
            "campaign_id": None,
            "campaign": None,
            "error": None,
            "created_at": time.time(),
            "updated_at": time.time(),
        }

    t = threading.Thread(
        target=_run_ingest_worker,
        args=(app, job_id, files_payload, faction_id, default_title),
        daemon=True,
        name=f"noesis-ingest-{job_id}",
    )
    t.start()
    return job_id


def _deterministic_window_fallback(win_idx: int, units: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[int, list[dict[str, Any]]]]:
    """Pure offline fallback ONLY when zero LLM keys exist on the machine."""
    lines = [ln.strip() for u in units for ln in (u.get("text") or "").splitlines() if len(ln.strip()) >= 6]
    nodes = []
    for i in range(min(4, max(2, len(lines) // 3 or 2))):
        sample = lines[i * 2] if i * 2 < len(lines) else f"核心要点 {i + 1}"
        detail = lines[min(len(lines) - 1, i * 2 + 1)] if lines else sample
        topic = re.split(r"[:：—\-]", sample)[0].strip()[:18] or f"知识要点 {i + 1}"
        nodes.append(
            {
                "topic": topic,
                "facility_name": f"{topic[:5]}信标",
                "archetype": "概念与辨析型",
                "manual": {
                    "intuition": f"围绕「{topic}」建立课程基础认知框架。",
                    "core": f"{sample}。{detail}"[:180],
                    "example": detail[:120],
                    "pitfall": f"注意结合上下文条件理解「{topic}」，避免脱离语境生搬硬套。",
                    "source": units[0]["label"] if units else f"第 {win_idx} 单元",
                },
            }
        )
    return (
        {
            "chapter_name": f"第 {win_idx} 教学星域",
            "subtitle": units[0]["label"] if units else "课程核心单元",
            "discipline": "通用课程",
            "nodes": nodes,
        },
        {},
    )


def _run_ingest_worker(
    app: Any,
    job_id: str,
    files_payload: list[tuple[str, bytes]],
    faction_id: str,
    course_title: str,
) -> None:
    try:
        # ---------------- STAGE 1: PARSE DOCUMENTS (4% -> 20%) ----------------
        all_units: list[dict[str, Any]] = []
        for idx, (fname, raw) in enumerate(files_payload, start=1):
            _update_job(
                job_id,
                stage="parsing",
                stage_index=1,
                percent=4 + int(14 * (idx - 1) / max(1, len(files_payload))),
                message=f"正在深度解析文档 ({idx}/{len(files_payload)})：{fname} ...",
            )
            parsed = parse_document_pages(fname, raw)
            all_units.extend(parsed)

        windows = group_into_chapter_windows(all_units)
        total_ch = len(windows)
        if total_ch == 0:
            raise MaterialError("未能从上传资料中提取到有效内容。")

        genre_name, genre_strategy = detect_material_genre([fn for fn, _ in files_payload], all_units)

        _update_job(
            job_id,
            stage="mapping",
            stage_index=2,
            percent=20,
            detected_genre=genre_name,
            pages_parsed=len(all_units),
            chapters_total=total_ch,
            message=f"已识别为【{genre_name}】（共 {len(all_units)} 页/节 → {total_ch} 星域）：{genre_strategy}...",
        )

        llm_cfg = resolve_llm_config()

        # ---------------- STAGE 2 & 3: CONCURRENT UNIFIED KNOWLEDGE + QUIZ EXTRACTION (20% -> 90%) ----------------
        extracted_chapters: dict[int, dict[str, Any]] = {}
        nodes_count = 0
        inline_qs_count = 0

        if llm_cfg:
            def _extract_one(w_i: int, win_units: list[dict[str, Any]]) -> tuple[int, dict[str, Any]]:
                content = _build_window_prompt_content(w_i, total_ch, win_units, (genre_name, genre_strategy))
                res = _call_llm_json(llm_cfg, _EXTRACT_SYSTEM, content, max_tokens=8192)
                if not res.get("nodes"):
                    raise ValueError("Empty nodes returned")
                return w_i, res

            with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, total_ch)) as pool:
                futs = {pool.submit(_extract_one, i + 1, w): i + 1 for i, w in enumerate(windows)}
                done_so_far = 0
                for fut in concurrent.futures.as_completed(futs):
                    w_i = futs[fut]
                    try:
                        _, ch_data = fut.result()
                    except Exception:
                        ch_data, _ = _deterministic_window_fallback(w_i, windows[w_i - 1])
                    extracted_chapters[w_i] = ch_data
                    done_so_far += 1
                    ch_nodes = ch_data.get("nodes") or []
                    nodes_count += len(ch_nodes)
                    inline_qs_count += sum(len(n.get("questions") or []) for n in ch_nodes)
                    pct = 20 + int(68 * done_so_far / total_ch)
                    _update_job(
                        job_id,
                        stage="authoring" if done_so_far * 2 >= total_ch else "mapping",
                        stage_index=3 if done_so_far * 2 >= total_ch else 2,
                        percent=pct,
                        chapters_done=done_so_far,
                        nodes_extracted=nodes_count,
                        questions_authored=inline_qs_count,
                        message=f"大模型已完成第 {done_so_far}/{total_ch} 星域《{ch_data.get('chapter_name', '')}》秘籍与考题精编（累计 {nodes_count} 知识点 / {inline_qs_count} 题）...",
                    )
        else:
            for i, w in enumerate(windows, start=1):
                ch_data, _ = _deterministic_window_fallback(i, w)
                extracted_chapters[i] = ch_data
                nodes_count += len(ch_data.get("nodes") or [])
                _update_job(
                    job_id,
                    percent=20 + int(68 * i / total_ch),
                    chapters_done=i,
                    nodes_extracted=nodes_count,
                    message=f"已提炼第 {i}/{total_ch} 单元知识点...",
                )

        # Optional Stage 3 pass ONLY for chapters whose nodes did not yet include inline `questions`
        quizzes_per_ch: dict[int, dict[int, list[dict[str, Any]]]] = {w_i: {} for w_i in range(1, total_ch + 1)}
        missing_quiz_chs = [
            w_i
            for w_i in range(1, total_ch + 1)
            if not any(n.get("questions") for n in (extracted_chapters[w_i].get("nodes") or []))
        ]
        total_qs = inline_qs_count

        if llm_cfg and missing_quiz_chs:
            def _author_quiz(w_i: int, ch_data: dict[str, Any]) -> tuple[int, dict[int, list[dict[str, Any]]]]:
                nodes_brief = [
                    {
                        "node_index": idx,
                        "topic": n.get("topic"),
                        "archetype": n.get("archetype"),
                        "manual": n.get("manual"),
                    }
                    for idx, n in enumerate((ch_data.get("nodes") or [])[:7])
                ]
                user_msg = (
                    f"学科领域：{ch_data.get('discipline', '')}\n"
                    f"章节：{ch_data.get('chapter_name', '')}\n"
                    f"知识节点列表：\n{json.dumps(nodes_brief, ensure_ascii=False)}"
                )
                q_res = _call_llm_json(llm_cfg, _QUIZ_SYSTEM, user_msg, max_tokens=7500)
                mapping: dict[int, list[dict[str, Any]]] = {}
                for entry in q_res.get("node_quizzes") or []:
                    if isinstance(entry, dict) and isinstance(entry.get("node_index"), int):
                        mapping[entry["node_index"]] = entry.get("questions") or []
                return w_i, mapping

            with concurrent.futures.ThreadPoolExecutor(max_workers=min(6, len(missing_quiz_chs))) as pool:
                futs = {pool.submit(_author_quiz, w_i, extracted_chapters[w_i]): w_i for w_i in missing_quiz_chs}
                q_done = 0
                for fut in concurrent.futures.as_completed(futs):
                    w_i = futs[fut]
                    try:
                        _, q_map = fut.result()
                    except Exception:
                        q_map = {}
                    quizzes_per_ch[w_i] = q_map
                    q_done += 1
                    total_qs += sum(len(v) for v in q_map.values())
                    pct = 78 + int(12 * q_done / len(missing_quiz_chs))
                    _update_job(
                        job_id,
                        stage="authoring",
                        stage_index=3,
                        percent=pct,
                        questions_authored=total_qs,
                        message=f"正在补全实战题库 ({q_done}/{len(missing_quiz_chs)} 星域，累计 {total_qs} 道考题)...",
                    )

        # ---------------- STAGE 4: COMPILE 3D CAMPAIGN & SAVE TO SQLITE (90% -> 100%) ----------------
        _update_job(
            job_id,
            stage="compiling",
            stage_index=4,
            percent=94,
            message="正在拓扑排布 3D 轨道空间站、前置依赖航线与章节首领...",
        )

        compiled_chapters = [
            _assign_chapter_layout(w_i, total_ch, extracted_chapters[w_i], quizzes_per_ch.get(w_i, {}))
            for w_i in range(1, total_ch + 1)
        ]

        # Infer nicer course title if user didn't pass a custom one
        first_disc = compiled_chapters[0].get("discipline", "")
        final_title = course_title
        if first_disc and first_disc not in final_title and len(final_title) <= 24:
            final_title = f"{final_title}（{first_disc}）"

        campaign_id = f"nm-{uuid4().hex[:12]}"
        state = create_campaign(
            faction_id=faction_id,
            chapters=compiled_chapters,
            course_title=final_title,
            course_source="uploaded",
            material_ids=[],
        )
        state["campaign_id"] = campaign_id

        with connection(app, write=True) as conn:
            conn.execute(
                "INSERT INTO noesis_campaigns (id, faction_id, course_title, state_json) VALUES (?, ?, ?, ?)",
                (campaign_id, state["faction_id"], state["course_title"], json.dumps(state, ensure_ascii=False)),
            )

        view = build_campaign_view(campaign_id, state)
        final_node_count = sum(len(c["nodes"]) for c in compiled_chapters)
        final_q_count = sum(len(n["questions"]) for c in compiled_chapters for n in c["nodes"])

        _update_job(
            job_id,
            status="completed",
            stage="completed",
            stage_index=4,
            percent=100,
            nodes_extracted=final_node_count,
            questions_authored=final_q_count,
            campaign_id=campaign_id,
            campaign=view,
            message=f"导入成功！共构建 {len(compiled_chapters)} 大星域、{final_node_count} 个零基础秘籍节点与 {final_q_count} 道实战考题。",
        )
    except MaterialError as exc:
        _update_job(job_id, status="failed", stage="failed", error=str(exc), message=str(exc))
    except Exception as exc:
        _update_job(
            job_id,
            status="failed",
            stage="failed",
            error=f"课程导入异常：{exc}",
            message=f"课程导入异常：{exc}",
        )
