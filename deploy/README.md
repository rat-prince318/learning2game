# EduGame Agent 浏览器版

[在线试玩](https://tywh202.github.io/EduGame-Agent/) / [English](https://tywh202.github.io/EduGame-Agent/?lang=en) / [课程源码](../README.md)

首页提供投篮配对、灯路远征重制版、智域矩阵和灯路远征原版四个入口。重制版可从头开始，也可直接体验矿车或龙王战。点击首页的影片按钮即可观看课堂演示、游戏实录和工具调用过程。

## 使用自己的资料

课件工坊支持 TXT、Markdown、DOCX、PPTX 和 PDF（含扫描件）。四款游戏共用同一套提取流程。

- **个人密钥（默认）** 可选 OpenAI 兼容接口、Anthropic Messages 或 Gemini。核对摘录后，浏览器将最多 36 段正文和本次输入的密钥直接发送到选定的 HTTPS 平台。该平台需支持浏览器跨域请求，可能收费。个人密钥与本地练习均可选择 1 到 4 个文件，每份最大 24 MiB。
- **开发者密钥** 在「AI 出题」下展开「开发者选项」，勾选「使用开发者密钥」并确认。每次选择 1 个非空文件，最大 10 MB，按 Windows 资源管理器计算为 10,485,760 字节。原文件在本机解析。检查正文后点击「发送给模型并生成」，课程服务会核对文件类型和大小，并将所选图像、关联文字和正文摘录发送给 deepseek-flash。刷新页面后需重新确认。
- **本地练习** 点击「填入示例」或每行写一组「术语：释义」，至少四组。投篮最多取前 12 组，其他游戏最多取前 48 组。浏览器负责解析、配题和保存进度。
- **存档** 请使用支持 WebGL、WebAssembly 和 IndexedDB 的桌面浏览器。首次进入游戏需要下载引擎。清除该站点的浏览器数据会清除本机进度。不同设备之间独立保存。

### 读图与核对

1. 选择课件后，浏览器先读取正文，在「课件图像」显示候选图、过滤和跳过的数量。点击缩略图可查看大图、来源和附近的文字。取消勾选可排除图像，正文摘录单独列在「核对发送内容」中。
2. 个人密钥默认「自动检测」。以实际选中的图像尝试视觉请求。遇到接口拒绝图像或返回无效内容时，自动尝试本机 OCR。选择「支持识图」会直接调用视觉模型。选择「仅支持文字」时图片留在本机，浏览器只把识别文字和正文摘录发给出题模型。密钥、网络、限流等错误会单独提示。
3. 点击「先识图，核对结果」检查识别出的数据、公式和关系，再决定使用哪些图。也可点击「识图并生成游戏」一次完成。下次上传前，已经识别的图在当前配置下可以复用。识别文本会附上原文件中的位置以及识别方式。
4. 生成的题目应给出解题所需的条件。对于来源为图像的题目，引文校验以识别出的文字为准。请结合原图核对小数点、上下标、单位和坐标轴。本机 OCR 适合中英文印刷文字，对曲线、箭头、手写和复杂公式的理解有限。

PDF 和 PPTX 超过 80 页时均匀取样。PDF 按页面检测图片和矢量图，Office 读取内嵌位图和带分类与数值缓存的部分原生图表。每份文件保留至多 32 张候选图，个人密钥和本机 OCR 每次最多选 24 张，开发者模式最多选 6 张。图像会压缩，重复图和装饰可能被过滤。所选图每批最多 6 张，识图与出题分别计费。

## 构建与验证

在仓库根目录使用 Python 3.11 或更高版本、Node.js 22 或更高版本、Git LFS 和带 libx264 的 FFmpeg。首次构建会下载并校验 Pyodide 及其依赖。六段影片取自 [docs/media](../docs/media/)。

~~~sh
git lfs pull --include="docs/media/classroom-pre/classroom-demo-light.mp4"
python -m pip install -r requirements-dev.txt
npm ci
python deploy/pages/build.py --out artifacts/website/EduGame-Agent
python deploy/media.py --out artifacts/website/EduGame-Agent
python -m http.server 8429 --bind 127.0.0.1 --directory artifacts/website
~~~

另开终端运行以下命令。已安装 Edge 时也可以把环境变量 *BROWSER_CHANNEL* 设为 *msedge*。

~~~sh
npx playwright install chromium
node deploy/check.mjs
node deploy/check-course.mjs
python -m unittest deploy.pages.test_documents
node deploy/check-images.mjs
node --test deploy/course-service/server.test.mjs
~~~

测试使用全新浏览器环境，检查双语排版、六段视频、四个游戏入口、星图和课件示例。可在命令末尾传入完整的线上首页 URL 进行发布后检查。

图片测试通过当前 Python 环境生成六份带图的临时文档。可用环境变量 `PYTHON` 指定安装了项目依赖的解释器。此测试实际运行本机 OCR，并在浏览器内模拟接口拒绝图片的响应。测试期间不会把文件送到模型平台。

### 发布结构

- [portal](portal/) 是双语入口及课件工坊。字体文件由站点直接提供。
- [PDF.js](https://github.com/mozilla/pdf.js) 与 [Tesseract.js](https://github.com/naptha/tesseract.js) 按需从本站加载。构建脚本校验版本和摘要，发布目录中的 `runtime/pdf/`、`runtime/ocr/` 包含许可证、渲染器与中英文字库。
- [pages](pages/) 将课程前端适配到 */EduGame-Agent/*。浏览器 Worker 运行同一套 Python 课程逻辑，SQLite 快照存到 IndexedDB。示例数据库由构建脚本新建。
- 发布时将生成的 *EduGame-Agent* 目录内容连同 *.nojekyll* 同步至[静态站点仓库](https://github.com/Tywh202/EduGame-Agent)的 main 根目录。课程仓库的变更需重新构建并同步后才会出现在网页上。

### 开发者出题服务

[课程云函数](course-service/server.mjs)和浏览器共用文件上限、提示词、原文核对与题目校验逻辑。用 `python deploy/course-service/package.py artifacts/edugame-course.zip` 打包，在腾讯云广州以 Node.js 18.15 Web 函数运行，超时 120 秒。将 `DEEPSEEK_API_KEY` 配置在函数环境变量中。更换部署地址时，更新 [course-import.js](pages/course-import.js) 中的 `courseService` 并重新构建网站。

浏览器检查实际文件长度。云端校验单份文件的大小声明、扩展名、语言和正文格式，`/v1/vision` 限制请求体为 1,470,000 字节，仅接受 JPEG 图片及其附近文字。`/v1/lessons` 请求体上限 112,000 字节，正文最多 36 段，每段最多 480 个 UTF-16 代码单元。原文件、文件名和个人密钥留在开发者请求之外。每次请求最多调用一次模型。每个运行实例限制 3 个并发和 10 分钟内 20 次请求，实例扩容和重启会影响计数。该限制用于缓解集中请求，费用仍需在模型平台查看。

### 视觉素材

灯路远征使用游戏封面、章节插图与角色素材，智域矩阵使用学派角色立绘。[字体目录](portal/fonts/)包含来自 [Google Fonts](https://github.com/google/fonts) 的 Inter、Noto Sans SC、Noto Serif SC 和 Ma Shan Zheng 的 WOFF2 字形子集及对应的 SIL Open Font License。

[投篮配对主视觉](portal/basketball.webp)使用内置图像生成工具创作。生成提示词如下。

> 一张横幅比例 3:2 的运动产品广告摄影。暖白色无缝摄影棚，微微仰拍。一个精细橙色皮革篮球即将穿过鲜橙红色篮圈，篮球居中稍靠上，白色编绳篮网在下方翻飞，右侧连接透明玻璃篮板，篮板从画面右侧斜出。完整的球，深黑色标准球缝，清晰荔枝纹，篮圈宽约画面 55%。凝固运动瞬间，明亮柔和的工作室布光，物理准确的光影和折射，精致极简。背景上缘平滑过渡到非常浅的暖灰白色。无字，无商标，无人物，无水印。

## Browser edition

Use the [English arcade](https://tywh202.github.io/EduGame-Agent/?lang=en) to launch all four games, watch the class demo, or try a minecart ride and the final duel directly. Use a desktop browser with WebGL, WebAssembly and IndexedDB. The engine downloads on first use. Saves are local to this browser and are removed when you clear site data.

Course Studio defaults to your own API key. Review the excerpts before sending them to your HTTPS provider. Browser access is required and charges may apply. The personal and local modes accept up to four PDF (including scans), PPTX, DOCX, Markdown or TXT files of at most 24 MiB each. Long documents may be sampled. Local practice needs at least four term-definition pairs and works without credentials.

For a trial, expand **Developer options**, enable **Use the developer API key** and confirm. Choose one nonempty file up to 10 MB (10,485,760 bytes, as in Windows Explorer). The browser checks its size and extracts the text. The service checks file metadata and sends selected images, nearby text and up to 36 excerpts to deepseek-flash. The key stays on the server. Refreshing the page resets consent.

### Image input

Inspect thumbnails and uncheck unwanted images. PDF pages containing diagrams and scans are rendered on this device. Word and PowerPoint also support embedded pictures and certain charts with cached data. At most 80 PDF pages or slides are sampled. Each file contributes up to 32 candidates. Choose up to 24 images with a personal key, or 6 in developer mode.

Auto-detect tries the selected images with your provider in batches of six. Rejected image inputs or unusable results can fall back to local English and simplified Chinese OCR. Use **Text only** to keep images on your device or **Vision model** to require visual input. Choose **Read images for review** to inspect the result before making questions. Image analysis and question generation are separate requests. Check mathematical notation, units, handwriting and relationships against the original. Quotes from images are verified against the extracted description.

To build, run the commands above from the repository root with Python 3.11+, Node.js 22+, Git LFS and FFmpeg. The smoke test accepts an optional deployed URL. Publish the generated site including *.nojekyll* at */EduGame-Agent/* after rebuilding.
