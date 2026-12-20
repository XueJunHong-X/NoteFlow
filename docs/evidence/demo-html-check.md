# NoteFlow v0.3.0 · 交互演示页验证记录

> 对象：`docs/demo/index.html`（单文件交付物）
> 日期：2026-12-21（Asia/Shanghai）
> 基线：`release/0.3.0` @ `6c8f82ffbaaa8512a93a856c0e6de3f5dad64eb8`
> 验证脚本：`docs/demo/verify_demo_page.py`（静态检查 + headless 浏览器逐点交互）

## 一、结论

- **42 项检查全部通过（0 失败）**：静态 7 项 + 浏览器 35 项。
- 控制台消息 **0 条**（无 error / warning）、未捕获异常 **0 条**。
- 断网（`context.offline=True`）+ `file://` 打开，全程 **只有 1 个请求**：页面文档本身。
- 6 步逐一点击走通；坏链 4 类拒绝 + 1 个对照通过，点击到出结果 **29–43 ms**（要求 ≤ 1 秒）。
- 页面文件：`139,460` 字节，SHA-256 `0b9081fccc6ed8423f5a1aa703e8e7edc817fb2dc736009c5c1fc811d48f6ae3`。

## 二、环境

| 项 | 值 |
|---|---|
| 浏览器 | Google Chrome 157.0.8103.38（headless，`--no-sandbox`） |
| 驱动 | playwright 1.61.0（Python 同步 API） |
| Python | 3.13.5（只用于生成与验证页面，页面本身不需要 Python） |
| 网络 | 浏览器上下文 `offline=True`，全程不发任何网络请求 |
| 打开方式 | `file:///…/docs/demo/index.html` |

复现命令：

```bash
python docs/demo/build_demo_page.py          # 重跑真实离线采集并生成页面
python docs/demo/verify_demo_page.py         # 静态 + 浏览器验证
python docs/demo/verify_demo_page.py --skip-browser   # 只做静态检查
```

## 三、静态检查（7/7 通过）

| 检查 | 结果 | 说明 |
|---|---|---|
| 固定标注常驻 | PASS | 页面含「演示数据，来自本地离线运行」，且顶部徽章常驻 |
| 无外链资源属性 | PASS | 静态 `src`/`href` 仅 1 处（`data:,` 图标），无外链 |
| 无外链脚本/样式 | PASS | 无 `<script src>`、无 `@import` |
| 无网络调用代码 | PASS | 页面 JS 不含 `fetch` / `XMLHttpRequest` / `WebSocket` |
| URL 只出现在说明文字里 | PASS | 全文唯一 URL 是断网演练用的 `http://127.0.0.1:9/v1`，属说明文字 |
| 无 API Key | PASS | 无 `sk-…` / `Bearer …` 形态片段；演练用占位密钥未进入页面 |
| 6 步导航存在 | PASS | 内联脚本定义 6 个步骤 |

## 四、浏览器检查（35/35 通过）

### 4.1 打开与全局

| 检查 | 结果 | 说明 |
|---|---|---|
| `file://` 断网可打开 | PASS | title=「NoteFlow v0.3.0 · 交互演示（单文件 · 离线）」 |
| 固定标注可见 | PASS | `#demo-label` 文本与要求一致 |
| 控制台 0 报错 | PASS | 控制台消息 0 条 |
| 无未捕获异常 | PASS | `pageerror` 0 条 |
| 无任何网络请求 | PASS | 请求 1 个（页面文档），非 `file://` 的 0 个 |

### 4.2 6 步逐点点击

| 步骤 | 结果 | 观察到的内容 |
|---|---|---|
| 1 导入示例 | PASS | 2 张合成样例图（缩略图内联为 data URI）；点「导入」后出现「已放入监听目录」 |
| 2 处理中 | PASS | 自动重放 `python demo.py --mock --clean` 的真实日志（45 行），含预处理/识别/渲染归档/清单 |
| 3 结构化 Markdown | PASS | 章节、重点加粗、关联概念、思维导图；可切「Markdown 源码」与第 2 篇笔记 |
| 4 课程索引 | PASS | 「共 2 篇笔记」的课程索引与课程总览均来自真实产物 |
| 5 双链 | PASS | 链接 5 条、**悬空链接 0 条**；冷启动阈值说明与 `--refresh-links` 幂等记录可见 |
| 6 复习卡 | PASS | 6 张卡片（覆盖 2 篇笔记全部章节），点击可翻转 |

### 4.3 坏链拒绝（P1-1）

| 预设 | 判定 | 规则 | 点击到出结果 |
|---|---|---|---|
| 端点不存在 `[[Limits Notes]]` | 拒绝 | R2 | 31.3 ms |
| 大小写不匹配 `[[calculus - limits]]` | 拒绝 | R3 | 39.8 ms |
| 路径越界 `[[../../etc/passwd]]` | 拒绝 | R1 | 41.9 ms |
| 端点无意义 `[[$x^2$]]` | 拒绝 | R4 | 29.0 ms |
| 对照：正确端点 `[[Calculus - Limits]]` | 通过 | R5 | 42.6 ms |
| 自定义 `Photosynthesis` | 拒绝 | — | 39.5 ms |

每条预设都附了**真实后端演练**记录（同一端点走 `organizer.archive_note`）：

- 端点不存在 / 路径越界：端点渲染为纯文本，**没有生成任何链接**；
- 大小写不匹配：后端把它归一成真实文件名 `[[Calculus - Limits|calculus - limits]]`，目标可解析，**不是死链**；
- 端点无意义：整条关联被跳过（`is_meaningful_endpoint=False`）；
- 演练后 vault 悬空链接 **0 条**；vault 之外新增文件 **0 个**。

### 4.4 失败态（P1-3）

| 失败态 | 退出码 | 中文原因（产品提示原文） | 不丢已完成页 |
|---|---|---|---|
| 无 Key | 2 | 未设置 NOTEFLOW_API_KEY，无法调用多模态模型。/ 可先设置环境变量后重试，或使用 --mock（离线自检）/ --dry-run（仅预处理）。 | vault 前后一致（4 个文件） |
| 断网 | 1 | 模型接口调用失败：网络连接失败：可能已断网，或接口地址不可达（已重试 2 次） | vault 前后一致（4 个文件）；失败页只写 `failures.jsonl` 一行 |
| 扫描件模糊 | 1 | 模型返回内容为空 | vault 前后一致（4 个文件）；另有「输出不可解析 → 待校对兜底」的真实补充分支 |
| 超大文件 | 1 | 内存不足，建议减少同时处理的文件 | 同批正常文件照常归档（成功 1 页，vault 留下 3 个 Markdown 文件） |

四种失败都在页面里给了「怎么触发 / 中文原因 / 下一步（出口）/ 不丢已完成页 / 真实证据（命令行与日志）」。

## 五、数据来源（全部为真实离线运行）

| 页面内容 | 来源 |
|---|---|
| 6 步主数据 | `python demo.py --mock --clean`（退出码 0）：2 篇笔记、课程索引、课程总览、清单、预处理图 |
| 样例图缩略图 | `tests/sample_images/*.png` 与 `output/demo/preprocessed/*.jpg` 压缩后内联为 data URI |
| 链接审计 | 构建脚本只读扫描 vault 的 `[[...]]`，逐条核对目标是否存在 |
| 链接方案 | `python -m src.linker <vault>` 真实输出（含冷启动阈值日志） |
| 刷新幂等 | `python main.py --refresh-links` 连跑两次：2/2 篇有变化 → 0/2 篇有变化 |
| 坏链演练 | 对每个端点真实调用 `organizer.archive_note` 归档进演练 vault |
| 失败态 | 四次真实 `python main.py --once` 运行（无 Key / 不可达接口 / 本地桩服务 / 内存上限注入） |
| 复习卡 | 由 `organizer.parse_markdown_note` 解析真实归档 Markdown 后按固定规则派生 |

诚实口径：识别结果来自仓库内置离线示例（`recognition_mode=mock`、`model=offline-sample`），**不是真实模型识别**；清单 `confidence=unsupported`；复习卡是演示视图，不是产品功能；失败态演练使用本地桩服务与内存上限注入，**未调用任何真实模型、未产生费用**。

## 六、未验证项

- Windows 实机（GUI、DPAPI、注册表、真实文件占用）不在本环境验证范围内。
- 真实多模态模型调用未验证：页面全部数据来自离线运行。
- 仅在 headless Chrome 157 上验证；Firefox / Safari / 移动端未逐一验证。
- 页面未做屏幕阅读器与键盘全量可达性验证（仅支持左右方向键切换步骤）。
- 30 秒录屏与截图对齐（P0-2 / P0-3）不在本阶段范围。
