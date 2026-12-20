# NoteFlow 改进交接（云端 AgentTeam 执行版）

**版本**：2026-12-21 ｜ **用途**：交给看不到本项目历史对话的云端执行团队，按本文即可独立开工
**目标**：在 12-25 初赛截止前，把 NoteFlow 从"能跑的原型"提升到"可被陌生人评审的提交物"，并修掉现存阻塞缺陷

---

## 1. 项目是什么

NoteFlow 是一个 Windows 桌面应用：用户把**手写笔记拍照/扫描**导入，程序识别版面与文字，生成**结构化的 Markdown 笔记**，再写入 Obsidian vault（自动建索引、双链、复习卡）。技术栈为 Python + tkinter，模型能力由用户自带 API Key（BYOK），全部数据留在本地，vault 写入使用本地加密与原子写盘。

它当前不是参赛新作品：仓库 2026-11-15 建库并发布 v0.1.0，赛事 11-18 才开始。**执行方不需要、也不允许处理资格问题**（见第 8 节红线）；本交接只负责代码与材料质量。

---

## 2. 仓库与基线（先核对，再动手）

- 仓库：`https://github.com/XueJunHong-X/NoteFlow.git`
- 分支与 HEAD（编写本文时的远端值）：

| 分支 | HEAD | 说明 |
|---|---|---|
| `main` | `87b84c1` | v0.1.2 蓝图基线；已有 tag `v0.1.0`、`v0.1.1`、`v0.1.2` |
| `feat/v0.2` | `171f2b0` | v0.2 开发线 |
| `feat/v0.2-submit` | `a507d06` | 提交线；**需求方口头给的是 `5eaab81`，存在快照差** |

**第一步必须执行**：

```
git fetch --all --tags
git rev-parse origin/main origin/feat/v0.2 origin/feat/v0.2-submit
git log --oneline -5 origin/feat/v0.2-submit
```

以 `rev-parse` 的实际结果为准；若与上表不一致，在 PR 描述里写明差异，不要硬切到本文的哈希。

**版本号现状（已知不一致，需修）**：
- `VERSION` 文件为 `0.2.0`；
- 提交信息却写 `v0.2.1`；
- 没有 `v0.2.1` tag，也没有对应 Release。
- 要求：以 `VERSION` 为唯一事实源，统一为 `0.2.1`（或统一回 `0.2.0` 并改提交说明），**二选一，不许两套并存**；本阶段不新建 Release（见红线）。

---

## 3. 环境与基线命令

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt          # 若文件名不同，以仓库实际为准
python -m pytest -q                      # 基线：94 例
python gui.py --selftest                 # GUI 自检，期望退出码 0
python demo.py --mock                    # 离线演示，期望生成 output/notes 且退出码 0
```

首次运行前先记录基线输出（截图或日志），改完后用同一命令对比。

**路径核对（已用 `git ls-tree` 验证）**：`VERSION` 在仓库根目录；`src/storage.py`、`tests/test_storage.py` 存在于 `feat/v0.2` 与 `feat/v0.2-submit`，**不在 `main`（v0.1.2）**；`src/appconfig.py` 在 `feat/v0.2` 存在，`feat/v0.2-submit` 的文件树里未出现——若确认已移除，D5 视为已完成，不要新建该文件。所有命令请在目标分支上执行，不要在当前 `main` 工作树上直接改。

---

## 4. 已知缺陷与证据

| ID | 现象 | 证据 | 根因判断 | 修复要求 |
|---|---|---|---|---|
| **D1** | Windows 下原子写盘抛 `PermissionError(13)` | `storage.atomic_write_text` 内 `os.replace`；`tests/test_storage.py:80` 并发用例稳定失败；Linux 全量 94 例中仅此 1 例失败 | Windows 上目标文件/目录被占用时 `os.replace` 不可重试成功 | 对 `PermissionError` 做有限次退避重试（如 5 次、50–400ms 指数退避），仍失败则降级为"写临时文件 + 提示用户关闭占用程序"，**不得静默吞错** |
| **D2** | `pages[].confidence` 恒为 `null` | 产物 JSON 中该字段从未赋值 | 置信度未从识别层透传 | 要么真实透传识别置信度，要么明确标注"该版本不提供置信度"并在 UI/文档写清，**不许保留恒 null 的假字段** |
| **D3** | `output/notes` 为空时 `--rebuild-vault` 恒 `0/0` | 空目录下重建结果为 0 成功 0 失败 | 未区分"没有输入"与"全部失败" | 空目录时输出明确文案（如"未找到可重建的笔记，请先导入"）并返回非零退出码；有输入时正常统计 |
| **D4** | 无 CI | 仓库无 `.github/workflows` | 未配置 | 新增 `windows-latest` + `ubuntu-latest` 双 job，跑 `pytest` 与 `gui.py --selftest`（headless 用 `xvfb` 或跳过 GUI 步骤） |
| **D5** | `appconfig.py` 写死个人工作区路径 | 文件内出现本机绝对路径 | 开发期硬编码 | 改为环境变量/用户目录默认值，缺失时给出可读提示，不崩溃 |
| **D6** | `feat/v0.2` 提交了 `artifacts/*.bundle` | 该分支文件树含 bundle 产物 | 误提交 | 从工作树删除并加入 `.gitignore`；**不重写历史**，只在后续提交中移除 |

---

## 5. 任务清单

> 每条都写清"改哪个文件、要什么行为、怎么验、是否阻塞发布"。P0 未全绿不得进入材料制作。

### P0（阻塞发布）

**T1 修 Windows 原子写盘（对应 D1）**
- 文件：`src/storage.py`（`atomic_write_text` 及其调用点）、`src/config.py` 中相关超时/重试配置
- 行为：并发写同一文件不抛未捕获异常；重试耗尽时给出可读错误并保留原文件
- 验收：`python -m pytest tests/test_storage.py -q` 连跑 10 次全绿；Windows 上并发用例 10/10 通过
- 通过标准：10 次运行 0 失败、0 未捕获异常

**T2 全量回归**
- 命令：`python -m pytest -q`
- 通过标准：**94 例 0 失败**（若新增用例，数量可增，但不得有 fail/error）
- 说明：Linux 与 Windows 各跑一遍，日志存 `docs/evidence/pytest-{os}.log`

**T3 修 `confidence` 与 `--rebuild-vault`（D2/D3）**
- 文件：识别结果模型与序列化处、vault 重建入口
- 验收：
  - `python demo.py --mock` 生成的 JSON 中 `confidence` 为数值或明确 `"unsupported": true`；
  - 清空 `output/notes` 后执行 `--rebuild-vault`，输出包含"未找到可重建的笔记"且退出码非 0；放入 2 篇后输出 `2/N` 形式的真实统计
- 通过标准：两种场景各录一段终端输出

**T4 保证既有入口不回归**
- 命令：`python gui.py --selftest`、`python demo.py --mock`
- 通过标准：均退出码 0；`demo.py --mock` 能产出可被 HTML 演示页直接使用的 2 篇笔记

**T5 清理个人路径与误提交产物（D5/D6）**
- 文件：`src/appconfig.py`、`.gitignore`
- 验收：全新机器（无该路径）启动不报错；`git ls-files | findstr bundle` 为空
- 通过标准：上述两条命令输出符合预期

### P1（不阻塞发布，但影响评审）

**T6 单文件交互 HTML 主入口**
- 文件：新增 `docs/demo/index.html`（单文件、内联 CSS/JS、无外链、无 Key）
- 行为：6 步可点——导入示例 → 处理中 → 结构化 Markdown → 课程索引 → 双链 → 复习卡；数据用 T4 的真实产物，页面注明"演示数据，来自本地离线运行"
- 验收：断网、无 Python、无 Key 的机器上双击打开，6 步全可走；控制台 0 报错
- 通过标准：录屏 30 秒无白屏、无 404

**T7 可演示的坏链拒绝**
- 文件：HTML 演示页 + `src/` 中双链校验逻辑（只读调用，不改算法）
- 行为：演示页提供"插入坏链"按钮，系统拒绝并显示原因（端点不存在/大小写不匹配/路径越界）
- 验收：点击后 1 秒内出现拒绝提示，且不生成死链
- 通过标准：演示视频中能看到"故意造坏链→被拒绝"

**T8 材料对齐**
- 文件：`docs/` 下截图清单与演示脚本
- 行为：7 张截图与脚本时间轴一一对应；截图不含第三方侧栏、本地路径、空态
- 验收：逐张核对清单
- 通过标准：脚本每一句都能在对应时间点的截图找到画面

**T9 CI（D4）**
- 文件：`.github/workflows/ci.yml`
- 行为：push/PR 触发，双平台跑 pytest
- 验收：Actions 页面出现绿色 check
- 通过标准：至少一次全绿记录；若当天无法配置，可延后但需在 PR 说明

### P2（有余力再做）

- T10 `VERSION` 与提交信息统一（见第 2 节），包内 `VERSION.txt` 同步；
- T11 README 增"评审 3 步验收"与包结构说明；
- T12 测试补到覆盖 D1/D3 的回归用例。

---

## 6. 交互与内容层（对应差距文档 P0/P1）

优先级从高到低，全部围绕"一个陌生人 30 秒内能看懂并点开"：

1. **单文件 HTML 主入口**（T6）——这是当前最大的缺口：现有 5 个 HTML 的 `<script>` 计数为 0，等于没有交互。
2. **截图与脚本对齐**（T8）——现有截图 1 张为空态、且带第三方侧栏；脚本 0:45–1:10 描述的界面元素在截图中不存在，属于材料自伤，必须先修。
3. **坏链拒绝演示**（T7）——NoteFlow 已有"悬空链接 0"的结果，但没人看得见；做成可点击的拒绝演示，才能把"严谨"变成可验证。
4. 视觉令牌（仅改能截图的部分）：暖纸底、深蓝主色、衬线标题、等宽数字；四态（空/加载/失败/极端）各有一张可用截图。

---

## 7. 验收与交付证据

改完必须在 PR 描述中给出以下**可复核证据**，缺一不予合并：

| 证据 | 形式 | 位置 |
|---|---|---|
| 全量测试 | 终端输出截图 + 日志 | `docs/evidence/pytest-windows.log`、`pytest-linux.log` |
| 并发用例 10 次 | 一段脚本输出（10 行 PASS） | `docs/evidence/storage-concurrency.log` |
| 自检与演示 | `gui.py --selftest`、`demo.py --mock` 退出码 | 同上目录 |
| 版本号 | 包内 `VERSION.txt` 内容 | 提交包根目录 |
| 包完整性 | `SHA-256` 值 | README「下载校验」章节 + 提交表单备注 |
| 交互演示 | HTML 录屏 30 秒 | PR 附件或 `docs/evidence/demo.mp4` |

测试通过标准统一为：**94 例 0 失败**（新增用例只增不减）；Windows 并发用例 10/10；`--rebuild-vault` 在空目录与非空目录下行为均符合 T3。

---

## 8. 红线（违反即回滚）

1. **不改 git 提交日期**，不 `rebase` 改历史，不删 11-15 的提交；
2. **不 force push**，不直接推 `main`，一切经 PR；
3. **不动** `v0.1.0`、`v0.1.1`、`v0.1.2` 三个 Release 及其资产；
4. **不把真实笔记、`.env`、`config.json`、API Key 打进包或提交**；
5. 不新建 `v0.2.1` tag/Release（本阶段只统一 `VERSION` 文本）；
6. 不提交 `artifacts/*.bundle` 等构建产物；
7. **不处理资格问题**：不修改建库时间、不在 README 里改写"赛前/赛期"表述，资格由需求方与主办方沟通。

---

## 9. 协作方式

- 分支：从 `feat/v0.2-submit` 切 `release/0.2.1`，每个任务一个 commit，信息用 `fix(storage): ...` / `feat(demo): ...` / `docs(evidence): ...`；
- PR 标题：`release: 0.2.1 可评审版本`；描述按第 7 节表格填证据；
- **GitHub 访问路线（需求方既定习惯）**：优先用本机 OpenBrowser 打开 GitHub 操作；确需自动化时，先在「代理控制台」启用专属代理规则，再用本机 GitHub 客户端；**不要临时借用 Clash 内核**；
- 禁止 `git push --force`；如需同步远端，用 `git pull --rebase` 前先与需求方确认。

---

## 10. 未决问题（执行前先问需求方）

1. `feat/v0.2-submit` 的真实 HEAD 是 `a507d06` 还是 `5eaab81`？（本文以 `rev-parse` 为准）
2. 版本号统一到 `0.2.1` 还是回到 `0.2.0`？
3. 交互 HTML 放在 `docs/demo/` 还是作为提交包根目录的 `index.html`？（影响"交付形态"判定）
4. 视频与 B 站/抖音上传由需求方本人完成，**不在本交接范围**。

---

*本文件自包含：所有命令、路径、验收标准均可在仓库内独立执行；不依赖任何历史对话。*
