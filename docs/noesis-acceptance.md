# 投篮配对与智域矩阵：本轮验收和演示指南

本轮范围是智域矩阵课程导入、审核、个性化、隐私与删除，以及投篮配对的回归和展示证据。《灯路远征》的生成、地图、战斗及报告业务逻辑没有修改。没有制作最终 PPT、PDF，也没有推送 GitHub。

## 改动与可以证明的事

| 项目 | 本轮实现 | 证据和边界 |
| --- | --- | --- |
| 个性化场景 | 同一资料按预习、精学、复习目标编写和审核；保存原始导入目标 | `noesis_profiles.py` 和 `test_noesis_personalization.py`；切换学派改变玩法与推荐，不调用模型重写已导入课程 |
| 多模态输入 | PPT 同页文字和图片、DOCX 正文嵌入图片、PDF 含文字图示页均保留 | `test_noesis_course_agent.py`；复杂 Office 图形组合、图表对象和 OCR 准确率尚未做全面验收 |
| 来源追踪 | 文件名、实际页码或 DOCX 正文块位置、稳定来源编号；逐字引文校验 | 笔记可展开来源摘录；图像摘录明确标为“视觉识别结果”，不充当原文引文 |
| 实际工具调用 | 模型调用读取、识图、编写、审核、修复工具，工具执行结果返回对话 | 模拟服务测试核查真实工具协议、顺序与结果回传；真实服务验证结果见下文，不把模拟调用当成真实模型证据 |
| 内容门禁 | 格式检查、独立盲解、原文/原图审核和目标适配检查；最多修复两轮 | 每节点至少两题、每章至少两节点；合格部分发布，重建编号和前置关系；其余显示遗漏原因 |
| 请求限制 | 每章 24、每次导入 96 次实际 HTTP 尝试，重试同样扣除额度 | 线程安全；额度耗尽保留已审核部分；无 tool call 或服务失败会明确失败，不自动降级 |
| 学习记录 | 区分起始练习、实际答错、历史复习项；实际答错优先推荐 | 答题次数、正确次数与游戏内进度独立；采集资源不增加答题统计；两节点课程任务可完成 |
| 隐私与清理 | 上传前说明实际模式和服务主机，课程删除凭证、来源关联删除、30 分钟终态缓存清理 | 数据库只保存删除凭证摘要；自动过期无需再访问；旧存档保持可玩但不追认为通过本轮审核 |
| 篮球 | 保留现有个性化、错题重点再练；资料文字和图片读取改用与智域矩阵相同的官方 DeepSeek 配置 | 合成操作包含错答、提示、正确作答、恢复和重点再练；同一份 27 页 PDF 已真实读取并生成 34 个带出处知识点。证据见 [篮球真实读取摘要](noesis-evidence/basketball-live-deepseek-01/summary.json) |

## 自动化验证

验收使用项目 `.venv`，而非系统 Python。测试包含错误答案、伪造引用、审核修复、部分发布、并发预算、断网约束、重定向凭证保护、删除权限、旧数据库迁移，以及来源缺失和缓存清理竞态。

```powershell
.\.venv\Scripts\python.exe -m pytest -q -m 'not live' --tb=short
npm test
npx playwright test tests/browser/noesis-readiness.spec.js tests/browser/noesis-language.spec.js tests/browser/basketball.spec.js tests/browser/hoop-controls.spec.js
```

浏览器使用 Windows Edge，覆盖中文、英文、390 × 844 手机布局、刷新恢复、任务过期后的课程恢复、删除取消/拒绝/成功、处理模式变化后取消上传。已检查 3D 星图、来源面板、手机隐私说明及篮球四篮筐截图。截图来自自动化操作。

最终计数和证据索引记录在 [本轮结果](noesis-evidence/RESULTS.md)。测试只能证明覆盖场景内的行为；模型审核准确率、学习收益和真人易用性仍需另做验证。

## 复现案例

自编资料位于 [sources](noesis-evidence/sources/README.md)，包含有界队列/栈的定义和一张独立状态图。图片中的具体元素顺序不重复写入文本，因此可以检查模型是否真正读取了图像。

官方 DeepSeek 的配置如下。`deepseek-flash` 当前同时支持文字、图片、JSON 和工具调用；`deepseek-v4.1-flash-1017` 是另一家服务商的模型 ID，不能配在 `https://api.deepseek.com`：

```dotenv
EDUGAME_MODE=live
DEEPSEEK_API_KEY=填写 platform.deepseek.com 创建的 Key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-flash
DEEPSEEK_VISION_MODEL=deepseek-flash
```

默认收集离线证据，不调用模型：

```powershell
.\.venv\Scripts\python.exe -m scripts.verify_noesis_readiness --output .local\readiness-offline-new
```

有明确服务配置后，才使用 `--live` 收集两组案例。每例上限 12 次实际请求，包含重试、审核；同一批原始字节分别用于 `lumina` 预习和 `arbiter` 复习。脚本要求新的输出目录，拒绝覆盖已有结果；不会自动重跑失败案例。

```powershell
.\.venv\Scripts\python.exe -m scripts.verify_noesis_readiness --live --output docs\noesis-evidence\live-new
```

如果密钥保存在本项目的 `.env`，在命令末尾加 `--env-file .env`；脚本默认不加载该文件，也不搜索其他应用配置。已有环境变量优先。

本项目尚未设置模型凭证时，两组案例按 `blocked` 保存，真实请求数为 0。不要把离线术语练习写成按学派生成的真实模型成果。配置方法见 [.env.example](../.env.example)，不要在报告、聊天、截图或 Git 中放入密钥。

每次证据保留输入文件与哈希、代码版本、处理模式和服务/模型名称、工具记录、审核摘要、实际请求数及服务商返回的 token 用量。`questions-reviewer-only.json` 专供审查答案和引文，不用于学生接口。`synthetic-round.json` 与篮球记录标为 `synthetic_api_behavior`，真实参与人数为 0。

每次运行还会保存单独的 `offline_noesis/` 本地规则案例；它用于验证答错、答对和复习的记账，不用于比较模型的预习/复习输出，也不能证明图像理解。

## 启动与课堂演示

1. 从仓库根目录运行 `python run.py`，进入 `/rpg/noesis/`。先展示上传前的处理说明。
2. 选择学派，上传 `bounded-containers.zh.md` 和 `queue-state.png`。离线模式会说明图像未分析、只做规则术语练习；模型模式需要可用的显式配置。
3. 打开“学习笔记 → 课程来源与检查”，展示原导入目标、审核状态、遗漏与工具记录；展开一个知识点的来源摘录。
4. 故意答错一次，再作答和复习，展示“实际答错”与“起始复习题”的区别。使用脚本录像时标注“自动化演示”。
5. 展示实际作答统计与游戏内进度。刷新确认恢复，再从“导入新课程”删除当前课程。
6. 篮球示例先展示上传 `Chapter 02.pdf` 后进入 `live` 读取，并打开一个“图示”来源；再展示同一题错投后保留、答对后推进、刷新恢复，以及报告中的重点再练。

两组真实模型案例成功后，再选择具有清晰图像引用与学习目标差异的内容作为正式主展示；不要仅展示加载动画或审核“通过”标识。

## 模式、数据与删除

- `EDUGAME_MODE=offline` 对智域矩阵是强约束：不解析隐式凭证、不调用外部模型。模型模式只读显式环境配置，禁止 HTTP 重定向携带凭证。界面显示实际服务主机，不显示密钥或完整私密 URL。
- 原文件和原图仅供导入期间使用。数据库保存课程、必要来源摘录、审核摘要和学习记录；图像原始像素用于来源复核后不写入课程。这里的自编验收输入是刻意保存的非私人测试资料。
- `POST /rpg/noesis/campaigns` 或 `POST /rpg/noesis/ingest` 仅在创建回执返回一次 `delete_token`。浏览器保存此凭证；轮询与查询不会重发。`DELETE /rpg/noesis/campaigns/{id}` 使用 `X-Noesis-Token`。
- 删除当前课程清除服务端战役/学习状态、关联导入缓存以及本浏览器的恢复记录。删除共用资料会连带删除引用它的智域矩阵课程。
- 正在导入的任务只存在内存中，进程重启会中断；已完成课程保存在数据库中，刷新或导入任务过期后仍可按创建回执中的课程 ID 恢复。
- 仍是本地、无账户原型；删除凭证并未提供多用户读取/游戏操作权限。公开部署前需增加用户身份和访问隔离。

旧存档或丢失浏览器删除凭证时，先停止服务器，再由本机管理员执行以下命令。替换为实际数据目录和课程 ID（地址栏 `campaign=` 后面的值）：

```powershell
.\.venv\Scripts\python.exe -m backend.cleanup --data-dir .local\offline --noesis-campaign nm-REPLACE
```

模型模式默认数据目录通常为 `.local/live`；如果配置了 `EDUGAME_DATA_DIR`，应使用该路径。清理完成后，旧浏览器地址不能恢复已删除课程。

## 小组仍需完成

1. 使用修正后的代码在新的结果目录重跑复习案例，并人工核查预习/复习差异、逐题答案唯一性、图示关系和引用。已完成的 `live-02` 失败记录必须保留。
2. 组织真实同学试用，记录任务完成情况、操作困难与学习反馈。与自动化行为记录分开统计。
3. 填写组员姓名、组长及各人的实际贡献，并核实已经向 TA 报备。
4. 依据真实验收结果制作至少六页单栏 PDF，明确每人贡献；准备 PPT，并把完整排练控制在 12 分钟以内。

报告中可呈现开发前后对比、失败原因及修复验证；不要声称已证明普遍正确率、学习提升或所有格式的完整理解。
