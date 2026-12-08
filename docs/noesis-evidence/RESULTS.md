# 本轮实际结果（2026-12-08）

代码、离线集成及浏览器回归已完成。使用官方 DeepSeek `deepseek-flash` 完成了一轮受限双案例验收：**预习案例完成，复习案例失败；共 12 次真实模型请求**。失败记录保留在 [live-02](live-02/summary.json)，没有用离线结果替代真实模型验收，也没有真实学生参与。随后又对截图中的 27 页 `Chapter 02.pdf` 执行了一次真实回归：**读取全部 27 页，4 个候选章节中部分发布 1 章**。审核阶段统计为 5 个知识点通过、10 道题通过；最终公开战役实际保存 **4 个知识点和 8 道题**。这两个口径必须分别引用，答辩时应以公开战役中的最终数量为准。该次运行共 43 次 HTTP 尝试，耗时 65.03 秒。结果见 [PDF 回归摘要](chapter02-pdf-regression-01/summary.json)。

截图里的报错不是文件上传失败，而是旧版课程处理流程连续丢内容：一份资料只渲染前 16 页图示，每个章节只保留前 4 张图，模型一次工具调用不规范就终止整章，生成引文又必须逐字命中排版顺序正常的 PDF 文本。当前版本已把图示覆盖提高到整份 27 页、每章图片容量提高到 8、改用排序后的 PDF 文本块、由程序提供稳定摘录编号，并在工具调用缺失时纠正重试一次。它现在可以发布通过审核的部分；但这次 4 个候选章节仍只有 1 章通过，所以不能表述成“27 页已经全部高质量导入”。

工作分支：`codex/noesis-course-readiness`。基线 `76c138ecaf0db0cb6a72b49aaa95ef5f1ca22243`；本轮远端 `main` 检查仍指向该提交。修改保留在本地工作区，未提交、未推送。输入、代码文件指纹与两案请求记录见 [live-02 manifest](live-02/manifest.json)。

PDF 回归修复后的完整回归为 **Python 557 passed、4 个既有 live 测试未运行；网页单元测试 50 passed；智域矩阵浏览器流程 8 passed**，`npm run check` 也通过。此前完整浏览器流程为 **16 passed**；投篮资料读取相关浏览器流程为 **11 passed**。仅有已知的 Starlette/httpx 测试客户端弃用提示，不影响通过结果。

## 案例结果

| 案例 | 输入/目标 | 实际结果 | 真实模型请求 |
| --- | --- | --- | ---: |
| `preview_zh` | 同一自编文字和队列图，预习 | 完成：1 章、2 节点、4 题；模型审核通过；图像分析工具执行并保留 2 个合格图片引用 | 8 / 12 |
| `review_zh` | 相同字节输入，复习 | 失败：写课程阶段 `model_output_truncated`；0 节点、0 题，未发布课程 | 4 / 12 |
| `offline_noesis` | 本地术语规则，单独的集成对照 | 完成：1 章、4 节点、8 题；状态为 `rule_checked`；图像未分析已明确记录 | 0 |
| 篮球完整回合 | 自编水循环资料，两种学习偏好 | 完成错投、提示、正确作答、刷新恢复、报告和重点再练 | 0 |
| 篮球资料读取修复 | `Chapter 02.pdf`，27 页、2,699,040 字节 | `live` 作业 31.0 秒完成，34 个知识点；读取、扫描页识读、图示分析和来源核对全部成功 | 真实 DeepSeek；作业接口不提供精确 HTTP 尝试次数 |
| 智域矩阵 PDF 回归 | 同一 `Chapter 02.pdf`，预习目标 | 完成部分发布：1 章，审核阶段通过 5 个知识点和 10 道题，最终公开战役保存 4 个知识点和 8 道题；另外 3 个候选章节因来源引文或修复范围未通过而剔除并保留原因 | 43 / 96 |

预习案例的模型顺序为 `read_course_sources`、`analyze_course_figure`、`author_course_chapter`、`review_course_chapter`，其间执行了程序侧结构检查、独立盲解和原图来源核查。课程确实使用了图中可见的 `FRONT/REAR`、`M/R/T`、`Capacity = 3` 和 `Current size = 3`；4 道题人工初看均有唯一答案，来源引文可由程序在原文或视觉识别记录中找到。预习与复习的差异仍无法评估，因为复习案例失败。

失败原因已定位到官方 `deepseek-flash` 的默认隐藏推理与结构化输出预算共同造成截断。代码现为官方 DeepSeek 关闭隐藏推理，并把结构化输出预算从 6500 提高到 16000；修正后一个小型 JSON 真实请求通过。`live-02` 没有重跑或覆盖，因此复习案例仍记录失败。工具协议、图像输入和 JSON 输出已由真实服务验证；模型审核准确率、目标适配质量和学习收益仍不能据此证明。

智域矩阵合成操作共 3 次作答，2 对、1 错，随后清除该实际错题复习项。篮球共 5 次有效作答，4 对、1 错；首次正确率 75%，本回合总正确率 80%，完成率 100%；重点再练选择弱项及一项对照概念。这里的百分比描述预先安排的自动化操作，不是学生成绩或学习增益。

## 证据入口

- [真实运行摘要](live-02/summary.json)、[输入、版本与请求记录](live-02/manifest.json)、[人工阅读说明](live-02/README.md)
- [原始文字](live-02/bounded-containers.zh.md)、[原始队列图](live-02/queue-state.png)、[输入设计与审核准则](sources/README.md)
- [预习公开课程](live-02/preview_zh/campaign-public.json)、[工具执行与审核结果](live-02/preview_zh/job.json)、[预习合成作答过程](live-02/preview_zh/synthetic-round.json)
- [预习题目和答案审查副本](live-02/preview_zh/questions-reviewer-only.json)，尚未完成具名人工审核
- [复习失败作业与遗漏原因](live-02/review_zh/job.json)、[复习失败摘要](live-02/review_zh/result.json)
- [离线规则集成公开课程](live-02/offline_noesis/campaign-public.json)、[合成作答过程](live-02/offline_noesis/synthetic-round.json)
- [篮球完整合成回合](live-02/court-offline.json)
- [篮球资料真实读取摘要](basketball-live-deepseek-01/summary.json)、[阅读说明](basketball-live-deepseek-01/README.md)
- [智域矩阵 PDF 回归摘要](chapter02-pdf-regression-01/summary.json)、[公开课程](chapter02-pdf-regression-01/campaign-public.json)、[运行说明](chapter02-pdf-regression-01/README.md)
- [Python 原始测试输出](validation/python.txt)、[网页单元测试输出](validation/javascript.txt)、[浏览器测试输出](validation/browser.txt)
- 截图：[星图](browser/course-map-desktop.png)、[来源面板](browser/course-provenance-desktop.png)、[中文手机隐私说明](browser/privacy-mobile-zh.png)、[英文手机删除入口](browser/privacy-mobile-en.png)、[篮球题目](browser/last-ball-on-court.png)、[四个选项](browser/last-ball-four-hoops.png)

证据 JSON 已检查：不含删除凭证、API 密钥字段、认证头或图片 base64。输入文件是为本轮编写的测试资料。公开课程和学生 API 不带答案键；独立的 `questions-reviewer-only.json` 故意保留答案供内容审查，请勿作为学生端数据使用。

## 课程要求还差什么

项目已有明确的学习场景、个性化目标、工具职责、调用流程和自动化证据。**尚不能声称完整完成教授要求的实证展示与交付**：

1. 复习案例仍需在新的结果目录重新验收；当前 PDF 回归本身保留 3 个未发布章节，说明真实材料上的通过率仍不稳定，不能外推为通用正确率。
2. 安排真实同学试用并填写反馈。模型审核、代码测试与合成操作都不能替代此项。
3. 确认组员、组长、实际贡献和 TA 报备。
4. 制作至少六页单栏 PDF（注明每人贡献）及 PPT；选取真实结果作为示例，排练不超过 12 分钟。

具体操作和限制见 [验收与演示指南](../noesis-acceptance.md)。
