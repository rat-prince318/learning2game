# 智域矩阵开发者模式

在本项目目录双击 `start-noesis-dev.cmd`。启动器会准备 Python 环境、选择可用端口，在对应服务就绪后自动打开新版游戏与开发面板。终端窗口需要保持运行；按 Ctrl+C 停止服务。

普通游戏使用 `start.cmd`。普通启动关闭开发接口，网址添加 `?dev=1` 也不会开启。

## 测试存档

首次进入，选择“新建内置课程测试”，或从“普通存档中的课程”复制已经导入的课程。复制保留当前进度和已经生成的题目，不重新调用模型。

开发库默认在项目的 `.local/noesis-dev` 中，普通库默认沿用既有配置（例如 `.local/offline` 或 `.local/live`）。来源库仅供读取；测试操作、重置和删除不会修改它。重置恢复测试创建时的快照，保留当前界面语言。

如果普通课程保存在另一个项目目录，可在 PowerShell 指定它的数据目录：

```powershell
.\start-noesis-dev.cmd --source-data-dir "C:\你的普通项目\.local\live"
```

目录应当包含 `edugame.sqlite3`。也可用 `--dev-data-dir` 指定开发数据目录；两者必须独立，不能相同或互相包含。没有来源库时仍可使用内置课程测试。

## 面板操作

- 场景：选择当前课程的章节、节点，然后直接进入地图、研读、编队、裂隙或战斗。场景切换自动撤退当前战斗并准备必要的解锁条件。
- 成长：修改算力、声望、熟练度，解锁章节或学士，切换阵营。攻击力和生命上限按正式成长规则计算。
- 战斗：“答对／答错”执行真实回合；“一键胜利／失败”共用正式奖励和章节结算，但不会增加答题次数。生命必须在 1 至上限之间，能量在 0 至上限之间。
- 检查：选择题目查看答案、解析、原文溯源，并复制或下载完整测试状态 JSON。

进入场景后面板自动收起。右上角 DEV 按钮随时展开；面板内按 Esc 收起。输入框和面板操作不会触发游戏战斗快捷键。

## 验证命令

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_noesis_dev.py tests/test_noesis_dev_launcher.py tests/test_noesis.py tests/test_noesis_localization.py tests/test_noesis_ingest_language.py -q
npm run check
npm run test:noesis-dev
```

浏览器验收使用独立的离线测试库，覆盖普通启动关闭开发接口、桌面和手机战斗、结算恢复、课程复制、导出和重置。截图保存在 `artifacts/noesis-dev-evidence`。
