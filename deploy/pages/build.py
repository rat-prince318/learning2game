"""Package the browser edition of EduGame Agent under /EduGame-Agent/."""
from __future__ import annotations

import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from zipfile import ZipFile, ZIP_DEFLATED

from ocr_assets import build_ocr
from pdf_assets import build_pdf

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PREFIX = "/EduGame-Agent"
RUNTIME = "https://cdn.jsdelivr.net/pyodide/v0.29.3/full/"
CORE = {
    "pyodide-lock.json": "3256ffc76388de0e37f4b34d42ab484268d1afc675179ff97b2a5bb14f84ccac",
    "pyodide.asm.js": "1263f02b5b26099b96112378156f242dd98b39a8201ba7765e5fe3d455c5ce91",
    "pyodide.asm.wasm": "e2f4ee75b325e35eb31bfb8c613d4dd5098f5502c156a97847686875b5025480",
    "pyodide.js": "718d40f1c015dd25ec724cc8fc4e2325d6a45a92ae225121ff6953f224a16f72",
    "python_stdlib.zip": "4298b6ee445cb724c3973437da47789752b9e6ff4e26619026b283ec801fc46b",
}
WHEELS = {
    "filelock-3.20.3-py3-none-any.whl": "4b0dda527ee31078689fc205ec4f1c1bf7d56cf88b6dc9426c4f230e46c2dce1",
    "pypdf-6.21.4-py3-none-any.whl": "33e4fb41ca352810eb4e9838aa0d82d6888a5f8bf682f43e99cce5faa666255c",
    "python_dotenv-1.2.2-py3-none-any.whl": "1d8214789a24de455a8b8bd8ae6fe3c6b69a5e3d64aa8a8e5d68e694bbcb285a",
    "python_multipart-0.0.34-py3-none-any.whl": "ebacd224bd686eee2f9aa1066a657affe07435a185834e05e5235e2e59173e91",
}


def cached(cache: Path, name: str, digest: str) -> Path:
    path = cache / name
    if path.exists() and sha256(path.read_bytes()).hexdigest() == digest:
        return path
    for attempt in range(4):
        try:
            if name in WHEELS:
                pkg, version, _ = name.split("-", 2)
                with urlopen(f"https://pypi.org/pypi/{pkg}/{version}/json", timeout=20) as request:
                    url = next(info["url"] for info in json.load(request)["urls"] if info["filename"] == name)
            else:
                url = RUNTIME + name
            with urlopen(url, timeout=50) as request:
                data = request.read()
            if sha256(data).hexdigest() != digest:
                raise ValueError(f"Checksum mismatch for {name}")
            path.write_bytes(data)
            return path
        except OSError:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def runtime(target: Path, cache: Path):
    cache.mkdir(parents=True, exist_ok=True)
    target.mkdir(parents=True, exist_ok=True)
    lock = cached(cache, "pyodide-lock.json", CORE["pyodide-lock.json"])
    packages = json.loads(lock.read_bytes())["packages"]
    required = dict(CORE)
    queue = ["fastapi", "openai", "pillow", "sqlite3"]
    while queue:
        pkg = packages[queue.pop().lower().replace("_", "-")]
        name = pkg["file_name"]
        if name not in required:
            required[name] = pkg["sha256"]
            queue.extend(pkg["depends"])

    def install(name):
        path = cached(cache, name, required[name])
        if path.suffix in {".whl", ".zip"}:
            (target / (name + ".txt")).write_bytes(base64.b64encode(path.read_bytes()))
        else:
            shutil.copyfile(path, target / name)

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(install, required))
    # Start downloading the pinned browser packages while WebAssembly boots.
    assets = sorted(name for name in required if name.endswith((".zip", ".whl")))
    loader = (HERE / "worker.js").read_text("utf-8").replace("__PACKAGES__", json.dumps(assets))
    (target.parent / "worker.js").write_text(loader, encoding="utf-8")
    return [cached(cache, name, digest) for name, digest in WHEELS.items()]


def game_text(name, text):
    # Limit URL rewrites to known static roots. A slash in game data, a math
    # expression or a regular expression must not affect scoring or save IDs.
    text = re.sub(r"""(['"\x60(])/(?=(?:rpg|matching|js|study|examples|styles\.css|tool-activity\.css|favicon\.svg)(?:[/?"'\x60)]|$))""",
                  lambda m: m[1] + PREFIX + "/", text)
    text = re.sub(r"""(\bhref\s*=\s*['"])/(?=[#?'"])""", lambda m: m[1] + PREFIX + "/", text)
    if name.endswith(".html"):
        text = text.replace("</head>", f'<link rel="stylesheet" href="{PREFIX}/fonts/type.css">\n</head>')
    if name.endswith(".css"):
        for family in (
            "'Segoe UI', 'Microsoft YaHei', 'PingFang SC', sans-serif",
            "'Segoe UI', 'Microsoft YaHei', sans-serif",
            "'Microsoft YaHei UI',\n    'PingFang SC',\n    system-ui,\n    sans-serif",
            '"Microsoft YaHei UI", "PingFang SC", "Noto Sans CJK SC", system-ui, sans-serif',
            '"MiSans","Microsoft YaHei",system-ui,sans-serif',
            '"Source Sans 3","Microsoft YaHei",system-ui,sans-serif',
            'system-ui,"Microsoft YaHei",sans-serif',
            'system-ui, "Microsoft YaHei", sans-serif',
        ):
            text = text.replace(family, "var(--ui-type)")
        # Menus and status labels share the UI faces. Keep calligraphy, maths
        # and the icon fonts defined by the individual games.
        text = re.sub(r"'Segoe UI',\s*'Microsoft YaHei',\s*sans-serif", "var(--ui-type)", text)
        text = re.sub(r"\bsystem-ui(?:,\s*sans-serif)?", "var(--ui-type)", text)
        text = text.replace("Georgia, 'Microsoft YaHei', serif", "LanternBook, var(--ui-type)")
        text = text.replace('Georgia,"Microsoft YaHei",sans-serif', "LanternBook,var(--ui-type)")
        if name == "rpg/noesis/styles.css":
            text = text.replace("'Chakra Petch', 'Noto Sans SC'", "'Chakra Petch', 'ArcadeText', 'ArcadeGames', 'Noto Sans SC'")
            text = text.replace("'ZCOOL XiaoWei',", "'ArcadeText', 'ArcadeGames', 'ZCOOL XiaoWei',")
    if name == "rpg/chronicle/game.js":
        text = text.replace("createCourseDesk({session,locale:()=>lang})",
                            "createCourseDesk({session,locale:()=>lang,externalUpload:'" +
                            PREFIX + "/course/?game=chronicle'})")
        text = text.replace("meta.firstElementChild.id='chronicle-language';", """
  meta.firstElementChild.id='chronicle-language';
  meta.append(button(tr('返回首页','Home'),()=>location.assign('""" + PREFIX + """/'),'cover-secondary'));""")
    if name == "rpg/noesis/app.js":
        # The local engine can still be booting when the page first paints.
        text = text.replace("function renderOnboarding() {",
                            "function renderOnboarding() {\n  el.btnLaunchCampaign.disabled = appState.ingestingBusy;")
    if name == "rpg/noesis/index.html":
        text = text.replace('id="btn-launch-campaign"', 'id="btn-launch-campaign" disabled')
        text = text.replace("</head>", '<link rel="icon" href="../../favicon.svg">\n</head>')
        text = text.replace('<script type="module" src="./app.js"></script>', """<script type="module" src="./matrix.js" onerror="import('./app.js')"></script>""")
        text = re.sub(r'<link\b[^>]*https://fonts\.g(?:oogleapis|static)\.com[^>]*>', '', text)
        text = text.replace("Back to Matching Studio", "Back to home").replace("返回配对工作室", "返回首页")
        text = text.replace("PDF, PPTX, DOCX, MD, TXT or images", "PDF, PPTX, DOCX, MD or TXT")
    if name == "rpg/noesis/course-care.js":
        text = re.sub(r"export function privacyHTML\(capabilities, lang\) \{.*?\n\}", """export function privacyHTML(capabilities, lang) {
  return '<p class="course-note" data-course-privacy>' + t(lang,
    '课程和进度保存在当前浏览器。选择本地练习时，课件只在本机处理。',
    'Your course and progress stay in this browser. Local practice reads documents on this device.') + '</p>';
}""", text, flags=re.S)
    if name == "rpg/world/world.js":
        text = text.replace("当前使用离线题库。教师可在服务端配置 DeepSeek，开启课程出题和知识笔记。",
                            "选择课程文件即可前往课件工坊，出发后可以翻阅手记。")
        text = text.replace("The offline question bank is active. Teachers can enable DeepSeek on the server for course questions and study notes.",
                            "Choose a file to open the course studio. Your fieldbook is available during the expedition.")
    if name == "index.html":
        text = text.replace("<body>", f"""<body>
    <aside id="opening-court" role="status">
      <strong></strong><progress max="1"></progress><a href="{PREFIX}/"></a>
    </aside>""")
        text = text.replace("</head>", f'<link rel="stylesheet" href="{PREFIX}/runtime/opening.css">\n</head>')
        text = text.replace('href="#games"', f'href="{PREFIX}/"')
        text = text.replace('id="sample-button"', 'id="sample-button" hidden')
    if name == "js/app.js":
        text = text.replace("run(boot);", "run(boot).finally(() => document.documentElement.classList.remove('opening-court'));")
        text = text.replace("const studio = location.pathname + '#create';", f"const studio = '{PREFIX}/';")
    if name == "js/api.js":
        text = text.replace("timeout = 30000", "timeout = 90000")
    return text


def frontend(site, samples):
    bridge = f'<script src="{PREFIX}/runtime/bridge.js?v=3"></script>'
    for folder in (ROOT / "public", ROOT / "deploy/portal"):
        games = folder == ROOT / "public"
        for f in folder.rglob("*"):
            if not f.is_file() or f.is_symlink():
                continue
            relative = f.relative_to(folder)
            if any(p.startswith(".") or p == "__pycache__" for p in relative.parts):
                continue
            name = relative.as_posix()
            out = site / ("studio/index.html" if games and name == "index.html" else name)
            out.parent.mkdir(parents=True, exist_ok=True)
            if f.suffix in {".js", ".css", ".html"} and ".min." not in f.name and "vendor" not in relative.parts:
                text = f.read_text("utf-8")
                if games:
                    text = game_text(name, text)
                else:
                    for lang, game_id in samples["courts"].items():
                        text = text.replace("__COURT_" + lang.upper() + "__", game_id)
                if f.suffix == ".html" and out.parent != site and "runtime/bridge.js" not in text:
                    text = re.sub(r"(<head\b[^>]*>)", r"\1" + bridge, text, count=1, flags=re.I)
                out.write_text(text, encoding="utf-8")
            else:
                shutil.copyfile(f, out)


def bundle(site, seed, wheels, samples):
    output = site / "runtime"
    data = BytesIO()
    with ZipFile(data, "w", ZIP_DEFLATED, compresslevel=7) as archive:
        for folder, prefix in ((ROOT / "backend", "backend"), (ROOT / "PartA/src/matching_agent", "matching_agent")):
            for f in sorted(folder.rglob("*")):
                if not f.is_file() or f.suffix not in {".py", ".json", ".sql"} or f.is_symlink():
                    continue
                if re.search(rb"\b(?:ghp_[A-Za-z0-9]{36}|sk-[A-Za-z0-9_-]{30,})", f.read_bytes()):
                    raise ValueError(f"Unexpected credential in {f.name}")
                archive.write(f, prefix + "/" + f.relative_to(folder).as_posix())
        for path in wheels:
            with ZipFile(path) as wheel:
                for name in wheel.namelist():
                    if not name.endswith("/"):
                        archive.writestr(wheel.getinfo(name), wheel.read(name))
        for name in ("browser_api.py", "documents.py", "authored_course.py"):
            archive.write(HERE / name, name)
        archive.write(seed / "edugame.sqlite3", "sample.sqlite3")
    (output / "course.zip.txt").write_bytes(base64.b64encode(data.getvalue()))
    bridge = (HERE / "bridge.js").read_text("utf-8").replace("__FIELD_BOOKS__", json.dumps(samples["books"]))
    (output / "bridge.js").write_text(bridge, "utf-8")
    for name in ("course-import.js", "course-vision.js", "opening.css"):
        shutil.copyfile(HERE / name, output / name)
    (site / ".nojekyll").touch()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "artifacts/website/EduGame-Agent")
    parser.add_argument("--cache", type=Path, default=ROOT / "artifacts/browser-cache")
    parser.add_argument("--seed", type=Path, help="Fresh fixtures from seed.py on the same source revision")
    args = parser.parse_args()
    site = args.out.resolve()
    with tempfile.TemporaryDirectory() as temp:
        seed = args.seed or Path(temp)
        if not args.seed:
            subprocess.run([sys.executable, "-B", str(HERE / "seed.py"), str(seed)], check=True)
        samples = json.loads((seed / "samples.json").read_bytes())
        wheels = runtime(site / "runtime/pyodide", args.cache)
        build_pdf(site / "runtime/pdf", args.cache)
        build_ocr(site / "runtime/ocr", args.cache)
        frontend(site, samples)
        subprocess.run(["node", str(HERE / "matrix.mjs"), str(site)], check=True)
        bundle(site, seed, wheels, samples)
    print("Site:", site)


if __name__ == "__main__":
    main()
