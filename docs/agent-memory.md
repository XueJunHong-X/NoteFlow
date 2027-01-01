# NoteFlow 项目记忆 · v0.4.0 开发交接

**下次接手先验证人工修改能否保住。** 在同一路径更新讲义时，历史主线和 Goodnotes 分支都曾覆盖手动修改。两个 M1 版本保住了旧稿，但追加一页仍触发整本识别。下一步应把“页面有没有变化”和“能否写入这份笔记”分开判断。

记录日期为 2027-01-01（UTC）。这是面向个人长期学习的开发交接，当前发布基线为 [v0.3.1](https://github.com/XueJunHong-X/NoteFlow/tree/v0.3.1)。v0.4.0 是规划目标。状态按下列提交记录，后续以目标分支的代码和复测证据为准。

## 1. 先核对开发起点

| 版本 | 已核实的内容 | 智能体接手时要做的事 |
| --- | --- | --- |
| [main · d2c1c22](https://github.com/XueJunHong-X/NoteFlow/commit/d2c1c2277397400f5058ff9a16b0cf730d26dd92) | 合入[阶段 0 记录](evidence/v04-stage0-ci-baseline.md)和[风险测试](../tests/test_v04_stage0_red.py)，当时记录了 8 项预期失败。 | 先查看现有用例和失败标记。预期失败不代表功能已修复。 |
| [feat/goodnotes-compose · 0a9e145](https://github.com/XueJunHong-X/NoteFlow/commit/0a9e1457efa7f89cc97388def4b2468527f9a564) | 按页对象引用拼接位图片段，引入页号与长标题命名配套。 | 核对[拼接测试](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/tests/test_goodnotes_compose.py)、[命名测试](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/tests/test_naming.py)和主线长标题断言，保留正文全标题及唯一性。 |
| [m1/risk-fixes · a9b3d60](https://github.com/XueJunHong-X/NoteFlow/commit/a9b3d605c683da8455e96f05ad7f1bce9506e2db) | 基于上述主线，增加完成判定、监听重试、写入保护、月报隔离、密钥处理和待确认稿。[M1 记录](https://github.com/XueJunHong-X/NoteFlow/blob/a9b3d605c683da8455e96f05ad7f1bce9506e2db/docs/evidence/v04-m1-risk-fixes.md)仍留一项产品决策。 | 核对 `completion_status`、`output/pending` 和受管笔记摘要。这个提交不含 Goodnotes 多片段拼接。 |
| 本地 M1 实验快照 | 基于 `0a9e145` 的未提交修改，使用 `managed-v1`、`pending-review` 和 `complete_in_vault`，含本地 `tests/test_m1.py`。 | 仅作比较。此文档分支未包含这套源码。其他环境不要假定这些名称或文件存在。 |

**先确认分支再判断问题是否解决。** 运行 `git status --short --branch`、`git rev-parse HEAD`，对照 `git log --oneline -5`。如负责整合，按模块核对两套 M1 的完成判定、回执格式、待确认目录和监听行为，再与 Goodnotes 加载器对齐。不要让两个版本的状态文件同时主导写入。旧记录缺少可信摘要时按未确认处理。

## 2. 待办与完成标准

[四个离线用例、分支对照和复现代码](evidence/agent-memory-repro.md)使用临时库。任务编号贯穿测试和交接记录。以下状态表示调研时的观察。

| 任务 | 现象与证据 | 建议修改位置 | 验收条件 |
| --- | --- | --- | --- |
| **NF-01 · P0 · 部分分支已保护** | 用例 D。在两页讲义的第一页正文写入手动修订，再追加第三页。主线与拼接分支丢失修订，两种 M1 均保留。 | `src/organizer.py`、`storage.py`、`cleanup.py`。覆盖前核对目标库、归属和最后一次写入摘要。 | 原稿逐字节不变。未登记、已修改、不可读、写前被编辑均保留原稿。新稿只有一个待确认版本，刷新和清理不能绕过检查。 |
| **NF-02 · P0 · 已复现** | 用例 A。三页索引中间只有 10 × 10 图片，末页被编号为 2，清单写成 2/2 完成。下次扫描跳过。 | [页对象拼接](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/loader.py#L481-L591)、`main.py`、`src/contracts.py`、`manifest.py`、`cleanup.py`。先列出原页，再记录每页提取状态。 | 显示 2/3，保留原第 3 页，指出原第 2 页无法提取的原因。允许补页，不得按完整任务跳过或清理。无可靠索引时标明顺序依据。 |
| **NF-03 · P0 · 已复现** | 用例 B。同一两页 PDF 独立读取有文字，放入原生包后两页的文字和图像路径都为空。 | [内嵌 PDF 转交](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/loader.py#L593-L617)只传图像路径。核对 `Page.text`、来源和背景页关联。 | 两页文字都保留。扫描页仍可渲染。没有有效内容的页必须显式报错或待补，不能计作成功。单页模板与真实单页内容分别验证。 |
| **NF-04 · P0 · 已复现** | 用例 C。同名讲义 10→11 页时，四个版本均调用模拟识别 11 次。远程 M1 产生额外路径，本地 M1 累加待确认稿。 | [来源指纹](https://github.com/XueJunHong-X/NoteFlow/blob/a9b3d605c683da8455e96f05ad7f1bce9506e2db/src/manifest.py#L67-L76)、[目标选择](https://github.com/XueJunHong-X/NoteFlow/blob/a9b3d605c683da8455e96f05ad7f1bce9506e2db/src/organizer.py#L524-L553)、`main.py`、`src/controller.py`。区分讲义身份、文件版本、原页标识和当前页序。 | 同库、同讲义、旧页与配置一致时，初次、原样、追加一页、再原样的调用数依次为 **10、0、1、0**。最终只有 11 篇课程页笔记，旧页无重写、无重复副本。改课或只重试写库不重发已成功识别的页面。 |
| **NF-05 · P1 · 待真实样本核对** | 原生包纯笔迹、拖动重排、删除、背景和批注可能影响可见页序。合成测试不能证明设备兼容性。 | 先用事件索引和官方导出 PDF 对照，参考下文两套解析器。 | 对 A/B/C 重排、删页、纯笔迹、混合背景逐页核验。未支持的页面明确提示导出 PDF，保留原件。 |

**NF-04 的边界**　文件名、修改时间或 `p003` 都不能单独证明是同一页。先支持末尾追加，验证旧页内容、顺序、识别输入类型、模型和参数。若同名换稿、插页重排或重复空白页无法可靠匹配，保留原稿并要求确认。缓存只用于复用结果，不能赋予覆盖权限。仅复用具备有效内容和正确模式的记录，示例、失败、取消、部分完成和待确认不能冒充正式完成。

## 3. 交付顺序

目标是让一份课堂讲义从离线预览、选课、按需识别到归档和复盘都能追溯来源。Windows 桌面入口、Obsidian Markdown、课程索引、Mermaid 和本地双链继续保留。对比发布版与开发分支时分别描述能力。

| 阶段 | 工作与依赖 | 最小验收 |
| --- | --- | --- |
| **M1 原稿与密钥** | 首先核对 NF-01，统一 CLI、桌面和监听的完成判断。隔离演示产物。密钥加密失败只留本次会话，不覆盖旧配置。 | 用假密钥检查配置、临时文件和日志。跨库、缺产物、同名不同来源、失败重启均不误跳过。重复触发受控并显示失败原因。 |
| **M2 离线预览与恢复** | 先完成 NF-02、NF-03，建立 NF-04 的页身份。按页加载，支持对照、取消、恢复和缺页提示。 | 断网无密钥也能预览。50 页 PDF 直接恢复到第 23 页，无需先生成前 22 页图像。请求数为 0，正式库、完成清单与监听记录不变。 |
| **M3 选课与确认** | 先按目录、文件名和已有文字建议课程。用户选定发送范围，监听只入待确认队列。完成 NF-04 的会话复用和持久化增量判断。 | 改选课程与仅重试写入不再识别。仅发送明确选择的页。对照旧稿、人工稿与新稿。取消或无效结果不写入正式库。 |
| **M4 分课程归档与复盘** | 将确认的课程、库和专属输出位置绑定到任务。切库重试仍写原目标。链接有歧义时不自动注入。 | 使用两个同名材料库，各成功 2 页，另有 3 页示例。单库月报只计 2 页。专属写入区外无改写或删除，导出不夹带待确认稿和密钥。目标库失联时暂停。 |
| **M5 发布前回归** | 同一提交验证 Windows 与 Ubuntu、长标题、路径占用、模拟服务、候选包和降级恢复。完成影响导入完整性的 NF-05 检查。 | 核对版本、包内文件、字节数和 SHA-256，演练中断和回滚。记录预期失败、跳过与未测项。未解决的 P0 和影响完整性的 P1 阻止候选版本放行。 |

原规划假设一名熟悉项目的开发者全职投入，M1 至 M5 分别估计 6–9、7–11、5–8、5–8、4–6 人日，合计 27–42 人日。这是原始估算，已完成工作、分支整合和新增的跨版本增量复用需要重新估算。完整矢量渲染、捆绑本地大模型和全库向量检索暂列为可选实验。

**待确认的产品决策**　[阶段 0 记录](evidence/v04-stage0-ci-baseline.md)与[远程 M1 记录](https://github.com/XueJunHong-X/NoteFlow/blob/a9b3d605c683da8455e96f05ad7f1bce9506e2db/docs/evidence/v04-m1-risk-fixes.md)均保留 `output/notes` 的选择。可恢复与页对应的中间 Markdown，或废弃该默认来源并调整重建入口和迁移说明。先查后续决定，未有明确结论时保留风险测试。这个选择不阻塞独立的原稿保护和缺页修复。

## 4. 九个开源项目怎么用

**工作流程最接近 Obsidian RAG，课程管理看 NoTeX，增量更新优先看 Petrify。** 本次未找到同时具备所有目标能力的整套替代。先参考工作方式和测试方法。项目名称链接到官方仓库，许可证和具体依据链接到固定提交。以下是源码与文档评估，未运行第三方软件，不能推断中文识别精度、速度或实际费用。模型、外部接口和依赖的条件另行核对。

| 项目 | 它能完成的工作 | 与 NoteFlow 的差异和借鉴点 |
| --- | --- | --- |
| [Obsidian RAG](https://github.com/aidankcwu/obsidian-rag) · [MIT](https://github.com/aidankcwu/obsidian-rag/blob/835493a546f53fed07da99c8d81ddbf726ca76f6/LICENSE) | [监听 PDF](https://github.com/aidankcwu/obsidian-rag/blob/835493a546f53fed07da99c8d81ddbf726ca76f6/obsrag/watcher.py#L22-L74)，[逐页送入 OpenAI 视觉模型](https://github.com/aidankcwu/obsidian-rag/blob/835493a546f53fed07da99c8d81ddbf726ca76f6/obsrag/ocr/vision.py#L11-L54)，保留 LaTeX。[检索已有库](https://github.com/aidankcwu/obsidian-rag/blob/835493a546f53fed07da99c8d81ddbf726ca76f6/obsrag/pipeline.py#L43-L128)，建议标签和关联笔记，写入后更新索引。 | 已有大量 Obsidian 笔记时最贴近。入口是导出的 PDF。先借鉴[图示旁折叠展示原页](https://github.com/aidankcwu/obsidian-rag/blob/835493a546f53fed07da99c8d81ddbf726ca76f6/obsrag/writer.py#L111-L147)，再用语义检索补充现有规则漏掉的关联，由用户确认。 |
| [NoTeX](https://github.com/dmharrington03/notex) · [MIT](https://github.com/dmharrington03/notex/blob/3e67fa6840a144fbb79ab122febc00ecccda99f6/LICENSE) | [按课程目录扫描讲义 PDF](https://github.com/dmharrington03/notex/blob/3e67fa6840a144fbb79ab122febc00ecccda99f6/README.md#L121-L151)，经 Mathpix 提取公式、插图，再用语言模型校订。维护处理状态，检测人工修改。 | 适合目录已分课的数学讲义。命令行按次运行，需接入外部服务。[可复用先前结果，分别重跑校订或写库](https://github.com/dmharrington03/notex/blob/3e67fa6840a144fbb79ab122febc00ecccda99f6/src/main.py#L856-L910)。NoteFlow 可把“改课程”和“重新识别”拆开。 |
| [Petrify](https://github.com/jo-minjun/petrify) · [MIT](https://github.com/jo-minjun/petrify/blob/a66d6b9b94296c17107f5c905c10c27f805d5097/LICENSE) | [Obsidian 插件](https://github.com/jo-minjun/petrify/blob/a66d6b9b94296c17107f5c905c10c27f805d5097/README.md#L60-L70)，监听多个外部目录，把 PDF、Viwoods 或 Supernote 的 `.note` 转为 Markdown 或 Excalidraw，支持本地 Tesseract.js 和云端 OCR。 | 适合常驻 Obsidian 的用户。这里的 `.note` 与 `.goodnotes` 格式不同。优先学习[按页增量更新](https://github.com/jo-minjun/petrify/blob/a66d6b9b94296c17107f5c905c10c27f805d5097/packages/core/src/page-diff.ts#L13-L71)和目录映射，保留 M1 的原稿检查。 |
| [rm-ocr](https://github.com/delize/remarkable-ocr-handwriting) · [MIT](https://github.com/delize/remarkable-ocr-handwriting/blob/5dfc5918d74d98f684280b58fd68eac28d6d085a/LICENSE) | [监听 reMarkable 文件、PDF 和图片](https://github.com/delize/remarkable-ocr-handwriting/blob/5dfc5918d74d98f684280b58fd68eac28d6d085a/README.md#L8-L53)，通过本地 Ollama 转写 Markdown，可选[第二次识别并标出分歧](https://github.com/delize/remarkable-ocr-handwriting/blob/5dfc5918d74d98f684280b58fd68eac28d6d085a/README.md#L594-L604)。 | 适合已有本地推理环境的用户。开启校订学习时，[按页对照上次模型稿、人工稿和新稿](https://github.com/delize/remarkable-ocr-handwriting/blob/5dfc5918d74d98f684280b58fd68eac28d6d085a/rm_verify.py#L436-L468)，必要时[备份旧稿](https://github.com/delize/remarkable-ocr-handwriting/blob/5dfc5918d74d98f684280b58fd68eac28d6d085a/ocr_daemon.py#L1158-L1178)。NoteFlow 可用相同对照方式提示差异，让人工编辑的原稿留在原位。 |
| [MarkItDown Notes WebUI](https://github.com/godweimd/markitdown-notes-webui) · [MIT](https://github.com/godweimd/markitdown-notes-webui/blob/b13a1610bedc17a40037009486871c65f140d47d/LICENSE) | [本地网页批量转换、预览公式和导出图文附件](https://github.com/godweimd/markitdown-notes-webui/blob/b13a1610bedc17a40037009486871c65f140d47d/README.md#L3-L22)。可选 RapidOCR、腾讯云 OCR 或智谱视觉模型。 | 适合先检查一批结果再导出。[自动模式优先云端，同名输出可能覆盖](https://github.com/godweimd/markitdown-notes-webui/blob/b13a1610bedc17a40037009486871c65f140d47d/README.md#L57-L73)。借鉴可选引擎和公式预览，发送页面前明确显示去向。作者也[披露了混合 PDF 漏识别和页数限制](https://github.com/godweimd/markitdown-notes-webui/blob/b13a1610bedc17a40037009486871c65f140d47d/README.md#L89-L95)。 |

### 原生 Goodnotes、可搜索 PDF 和复习

**先区分原生笔记和导出的 PDF。** [Goodnotes 官方说明](https://support.goodnotes.com/hc/en-us/articles/7352786555279-How-to-Set-Up-Auto-Backup-in-Goodnotes)中，iOS/iPadOS 自动备份可同时保存原生文件和 PDF。[扁平化导出](https://support.goodnotes.com/hc/en-us/articles/8537070839183-Choose-Between-Editable-and-Flattened-PDF-Export)在启用手写识别时可包含可搜索文字。已有文字、看得见笔迹、能够编辑原笔画是三项不同能力。

| 项目 | 覆盖范围 | 对 NoteFlow 的用途 |
| --- | --- | --- |
| [Document Parser for GoodNotes](https://github.com/Kaih1825/parser-for-goodnotes) · [MIT](https://github.com/Kaih1825/parser-for-goodnotes/blob/ca169c89696b0f8cc8c9f94b833515ce59ddbef5/LICENSE) | [解析 Goodnotes 5/6 原生包](https://github.com/Kaih1825/parser-for-goodnotes/blob/ca169c89696b0f8cc8c9f94b833515ce59ddbef5/README.md#L5-L18)，处理笔画、文本和背景，可导出 JSON、SVG、PDF。作者说明[罕见格式可能需要额外适配](https://github.com/Kaih1825/parser-for-goodnotes/blob/ca169c89696b0f8cc8c9f94b833515ce59ddbef5/README.md#L58-L85)。 | 先用作页序和矢量笔迹的对照工具。它从[事件记录排除删除页并处理重排](https://github.com/Kaih1825/parser-for-goodnotes/blob/ca169c89696b0f8cc8c9f94b833515ce59ddbef5/src/goodnotes_re/archive.py#L175-L247)。能重建页面仍需另做手写转文字。 |
| [goodparse](https://github.com/franzthiemann/goodparse) · [GPL-3.0](https://github.com/franzthiemann/goodparse/blob/9aa333ee8146d8ed055d456f0d3feb5f53235e09/LICENSE) | [保留笔画并输出 Xournal++、Excalidraw 或 PDF](https://github.com/franzthiemann/goodparse/blob/9aa333ee8146d8ed055d456f0d3feb5f53235e09/README.md#L1-L14)。[保留空页并关联背景及背景页码](https://github.com/franzthiemann/goodparse/blob/9aa333ee8146d8ed055d456f0d3feb5f53235e09/src/goodparse/archive.py#L108-L145)。 | 借鉴[逐页视觉回归测试](https://github.com/franzthiemann/goodparse/blob/9aa333ee8146d8ed055d456f0d3feb5f53235e09/tests/test_visual.py#L33-L48)，用同一本笔记的官方 PDF 核对页数和图层。[排版和铅笔纹理仍有差异](https://github.com/franzthiemann/goodparse/blob/9aa333ee8146d8ed055d456f0d3feb5f53235e09/README.md#L208-L232)。建议独立对照，暂不把源码并入现有 [MIT 项目](../LICENSE)。 |
| [Goodnotes Obsidian Lite](https://github.com/privEgem/goodnotes-obsidian-lite) · [MIT](https://github.com/privEgem/goodnotes-obsidian-lite/blob/158784dd351c09f06071dddb2174fef4195e3aad/LICENSE) | [按需检查文件变化，提取 PDF 文字并映射目录](https://github.com/privEgem/goodnotes-obsidian-lite/blob/158784dd351c09f06071dddb2174fef4195e3aad/sync.py#L65-L143)。[没有手写 OCR 或持续监听](https://github.com/privEgem/goodnotes-obsidian-lite/blob/158784dd351c09f06071dddb2174fef4195e3aad/README.md#L102-L113)，源变更会覆盖笔记，源未变时产物丢失也会跳过。 | 若只需要将有文字层的 PDF 变为 Markdown，这是轻量选择。可借鉴[执行前只列出变化](https://github.com/privEgem/goodnotes-obsidian-lite/blob/158784dd351c09f06071dddb2174fef4195e3aad/README.md#L24-L33)，继续核对本项目的目标库、已有产物和手改情况。 |
| [Obsidian Study Flow](https://github.com/crown-sports/obsidian-study-flow) · [MIT](https://github.com/crown-sports/obsidian-study-flow/blob/2d1b9b8319633d12488dd12ea7fb2ca7848a427a/LICENSE) | [从 PDF 选区到个人理解、草稿、复习卡和原文回跳](https://github.com/crown-sports/obsidian-study-flow/blob/2d1b9b8319633d12488dd12ea7fb2ca7848a427a/README.md#L7-L27)。[依赖 PDF++ 和 Spaced Repetition](https://github.com/crown-sports/obsidian-study-flow/blob/2d1b9b8319633d12488dd12ea7fb2ca7848a427a/README.md#L61-L67)，不含 OCR，作者注明 Windows 实际操作待验证。 | 在已有笔记上补复习步骤。建议 NoteFlow 先导出来源与页码，在复盘中加“回到原页”。原件不在库内时提供本地打开或重新定位，避免写出打不开的链接。 |

**近期使用建议**　原生包中有重要手写批注时，可单独把已核对笔迹的 PDF 放入收件箱，另存原生文件以便继续编辑。若同时监听两种备份，同一讲义可能重复处理。可搜索的 PDF 也要检查图示和批注，文字层未必覆盖这些内容。**核对实现细节**　[Petrify 的增量分支](https://github.com/jo-minjun/petrify/blob/a66d6b9b94296c17107f5c905c10c27f805d5097/packages/core/src/petrify-service.ts#L75-L128)可复用已有内容，但其 [PDF 解析器](https://github.com/jo-minjun/petrify/blob/a66d6b9b94296c17107f5c905c10c27f805d5097/packages/parser/pdf/src/pdf-parser.ts#L142-L196)仍逐页渲染，并按页序生成标识。借鉴时分别统计渲染页数与实际识别次数。原生包另查 [goodparse 的位置排序](https://github.com/franzthiemann/goodparse/blob/9aa333ee8146d8ed055d456f0d3feb5f53235e09/src/goodparse/archive.py#L254-L300)。遇到同一讲义同时备份两种格式时，先由用户选择导入来源，避免重复归档。

## 5. 下次接手与回填

建议从以下任务开始。用户已经指定其他任务时，以本轮目标为准。

> 阅读 `docs/agent-memory` 分支的 `AGENTS.md`、`docs/agent-memory.md` 和 `docs/evidence/agent-memory-repro.md`。在指定开发分支核对 NF-01，用合成用例 D 验证人工修订是否保留。已有保护则补回归证据，仍覆写则先补失败测试再最小修复。随后按授权推进 NF-02 和 NF-03。报告基线、改动、验证结果和剩余差异。

在干净的临时检出目录运行适用于该分支的测试。主线优先检查 `tests/test_v04_stage0_red.py`、`tests/test_manifest_v2.py`、`tests/test_cleanup.py` 和 `tests/test_controller_generation.py`。拼接分支另查 `tests/test_goodnotes_compose.py` 和 `tests/test_naming.py`。对照 `tests/test_v03_stage6.py` 检查长标题。执行 `python -m pytest -q -rxXs` 并区分正常通过、预期失败、意外通过及跳过。不要把修改预期或删用例当作修复。

每次交接保留原有实测记录，在新条目中写下 `日期 / 任务编号 / 分支与提交 / 复现结果 / 改动和测试 / 未测项 / 回退方法 / 下一步`。若涉及写入或迁移，先在临时副本测试。误写时停队列和监听，保留现场，只恢复确认未被用户继续修改的文件。发布、推送其他分支或更换个人库配置需依据当次任务授权。
