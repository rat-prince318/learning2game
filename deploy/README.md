# EduGame Agent 浏览器版

[在线试玩](https://tywh202.github.io/EduGame-Agent/) / [English](https://tywh202.github.io/EduGame-Agent/?lang=en) / [课程源码](../README.md)

首页提供投篮配对、灯路远征重制版、智域矩阵和灯路远征原版四个入口。重制版可从头开始，也可直接体验矿车或龙王战。点击首页的影片按钮即可观看课堂演示、游戏实录和工具调用过程。

## 使用自己的资料

课件工坊支持 TXT、Markdown、DOCX、PPTX 和可选取文字的 PDF。每次最多选择 4 个文件，每个上限 24 MiB。长文档会抽样，图片和扫描页请先转为文字。

- **本地练习**。点击「填入示例」或每行写一组「术语：释义」，至少四组。投篮最多取前 12 组，其他游戏最多取前 48 组。浏览器负责解析、配题和保存进度。
- **自选模型**。普通讲义可选 OpenAI 兼容接口、Anthropic Messages 或 Gemini。核对摘录后，浏览器把最多 36 段正文和本次输入的密钥直接发送到指定的 HTTPS 平台。平台须允许浏览器跨域请求，可能收费。页面会检查原文引用和选项格式。答案仍需结合原文判断。
- **存档**。请使用支持 WebGL、WebAssembly 和 IndexedDB 的桌面浏览器。首次进入游戏需要下载引擎。清除该站点的浏览器数据会清除本机进度。不同设备之间独立保存。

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
~~~

测试使用全新浏览器环境，检查双语排版、六段视频、四个游戏入口、星图和课件示例。可在命令末尾传入完整的线上首页 URL 进行发布后检查。

### 发布结构

- [portal](portal/) 是双语入口及课件工坊。字体文件由站点直接提供。
- [pages](pages/) 将课程前端适配到 */EduGame-Agent/*。浏览器 Worker 运行同一套 Python 课程逻辑，SQLite 快照存到 IndexedDB。示例数据库由构建脚本新建。
- 发布时将生成的 *EduGame-Agent* 目录内容连同 *.nojekyll* 同步至[静态站点仓库](https://github.com/Tywh202/EduGame-Agent)的 main 根目录。课程仓库的变更需重新构建并同步后才会出现在网页上。

### 视觉素材

灯路远征使用游戏封面、章节插图与角色素材，智域矩阵使用学派角色立绘。[字体目录](portal/fonts/)包含来自 [Google Fonts](https://github.com/google/fonts) 的 Inter、Noto Sans SC、Noto Serif SC 和 Ma Shan Zheng 的 WOFF2 字形子集及对应的 SIL Open Font License。

[投篮配对主视觉](portal/basketball.webp)使用内置图像生成工具创作。生成提示词如下。

> 一张横幅比例 3:2 的运动产品广告摄影。暖白色无缝摄影棚，微微仰拍。一个精细橙色皮革篮球即将穿过鲜橙红色篮圈，篮球居中稍靠上，白色编绳篮网在下方翻飞，右侧连接透明玻璃篮板，篮板从画面右侧斜出。完整的球，深黑色标准球缝，清晰荔枝纹，篮圈宽约画面 55%。凝固运动瞬间，明亮柔和的工作室布光，物理准确的光影和折射，精致极简。背景上缘平滑过渡到非常浅的暖灰白色。无字，无商标，无人物，无水印。

## Browser edition

Use the [English arcade](https://tywh202.github.io/EduGame-Agent/?lang=en) to launch all four games, watch the class demo, or try a minecart ride and the final duel directly. Use a desktop browser with WebGL, WebAssembly and IndexedDB. The engine downloads on first use. Saves are local to this browser and are removed when you clear site data.

Course Studio reads up to four text-based PDF, PPTX, DOCX, Markdown or TXT files, up to 24 MiB each. Long documents may be sampled. Local practice uses at least four term-definition pairs, one per line. It works without credentials. For free-form notes, you can review the excerpts and send them to a compatible HTTPS model provider using your own key. This requires browser access on the provider side and may incur charges. The key is used for that request only.

To build, run the commands above from the repository root with Python 3.11+, Node.js 22+, Git LFS and FFmpeg. The smoke test accepts an optional deployed URL. Publish the generated site including *.nojekyll* at */EduGame-Agent/* after rebuilding.
