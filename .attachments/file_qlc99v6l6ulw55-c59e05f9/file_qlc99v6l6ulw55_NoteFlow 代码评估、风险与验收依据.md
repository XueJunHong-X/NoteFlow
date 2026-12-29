长期自用最需要保证三件事。每次导入都能解释哪些页进了库，重试不会覆盖手写补充，示例记录不会阻止下一次真实识别。现有代码有可复用的归档、清单和单文件写入机制，建议集中修正它们之间的判断条件。

# 评估范围与依据

以《NoteFlow 交接文档》和《NoteFlow 评估提示词》为检查线索，核对本地 Git、关键源码、测试用例、日志、演示文件及 GitHub 提交检查。下文行号对应 [0a9e145](https://github.com/XueJunHong-X/NoteFlow/commit/0a9e1457efa7f89cc97388def4b2468527f9a564)。未运行程序、识别、清理或测试。以下评分是基于静态检查的判断，10 分代表有覆盖日常关键场景的实现和可复核验证，不代表识别准确率。

| 维度 | 分数 | 依据 |
| - | -: | - |
| 学习用途 | 8/10 | 识别后能形成可检索的笔记、双链、课程索引和月报。尚未测量真实课程笔记的校对时间。 |
| 架构与写入 | 7/10 | 归档集中，单文件原子替换和故障记录可复用。覆盖判断仍依赖显示名称。 |
| 日常可靠性 | 5/10 | 离线、换库和部分失败时，用户看到的完成状态可能与实际不同。 |
| 测试与证据 | 6/10 | 有两平台工作流和历史日志。当前分支缺少可见的通过记录，长标题规则存在冲突。 |
| 文档准确性 | 7/10 | README 已披露离线限制，演示页校验说明需要按版本更新。 |
| 参赛材料 | 6/10 | 有新版演示附件和视频，导航仍混用旧路径。仅评价材料一致性，不推断参赛资格或提交结果。 |

# 最影响日常使用的风险

P0 表示可能覆盖用户内容、让示例冒充正式结果或阻断真实导入。P1 表示可能漏页、漏重试或误导复盘。P2 表示维护和交付问题。以下影响是对已核实代码路径的推演，未发现或认定用户已遭遇损失。

## P0 · 离线结果可能挡住真实识别

用户已配密钥但选了离线示例时，界面检查仍可通过。运行配置清空密钥，批处理随后采用示例识别。成功时清单可同时保存 `mock` 和 `done`。这与内置演示不同，后者已有独立的 `sample-demo/vault`。

同一输出目录下，原路径和改名副本两种去重都只检查完成状态及内容摘要。换成真实模式、改目标库或移走笔记后，旧记录仍可能使任务跳过。建议仅在目标库、识别模式、内容、完整性及已归档笔记都匹配时跳过。旧记录缺证据时提示复核，避免自动调用付费接口。

证据见 [界面检查](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/ui/app.py#L893-L910)、[运行配置](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/appconfig.py#L393-L406)、[批处理](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/controller.py#L325-L393)、[演示隔离](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/controller.py#L474-L478)、[清单写入](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/main.py#L321-L353)及[两条去重路径](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/manifest.py#L198-L245)。

## P0 · 同名来源和人工修改可能被覆盖

假设两个目录各有一份内容不同的“讲义.pdf”，同一页被归到同一课程且标题相同。程序用文件名加页序号生成来源文字。归档时若目标路径和来源文字相同，就可能直接复用旧文件。虽然已记录来源指纹，但选取目标时没有比较它。现有指纹又包含大小和修改时间，无法单独代表长期稳定的文档身份。

旧笔记仅明确保留特定尾部内容，正文中间的批注没有同等保证。旧笔记解析失败时仍可能写入。建议发现来源冲突、人工编辑或无法读取旧稿时保留原文件并输出待核对副本。测试应比较原笔记修改前后的完整字节，在不同来源同名与同来源重跑两种情况下均验证。

证据见 [来源生成](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/main.py#L231-L256)、[来源指纹](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/manifest.py#L67-L74)、[目标选择及尾部保留](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/organizer.py#L423-L476)和[原子写入](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/organizer.py#L515-L518)。原子替换可防止半写文件，无法判断内容是否应该覆盖。

## P1 · 监听可能漏掉失败任务

监听先按路径和修改时间过滤，再查清单。处理回调正常返回时即标记已处理，而零产出、部分成功也可能正常返回。只改清单会遗漏这个入口。建议监听与手动导入共用完成判定，失败或取消进入可重试列表，限制自动重试次数，防止重复计费。

证据见 [监听缓存](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/watcher.py#L33-L64)、[提交与标记](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/watcher.py#L158-L200)及[回调](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/controller.py#L605-L630)。

## P1 · GoodNotes 可能少页却显示完成

假设页对象顺序为 1、2、3，仅中间一页没有可用位图。估算阶段可能显示 3 页，提取阶段把可用的两页重排为 1、2。两页都成功时清单可能记为 2/2。现有代码已提示提取序号不一定对应真实页码，并把跳过情况写入日志，但完成条件没有反映差额。

建议保留页对象顺序与缺失原因，显示“已归档 2/3，第 2 个页对象无法读取，请导出 PDF”。缺页或总数未知时不自动放行清理。现有清理还有真实模式、失败记录和云端副本等检查，不能据此断言一定会误删。另需保留内嵌多页 PDF 的文字字段，当前转成新页面时只传图片路径，文字页可能两者皆空。

证据见 [估算](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/loader.py#L184-L204)、[提取总数](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/loader.py#L122-L130)、[跳页与内嵌 PDF](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/loader.py#L574-L638)、[文字页构造](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/loader.py#L277-L283)、[空页面处理](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/main.py#L109-L115)及[清理条件](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/cleanup.py#L447-L476)。

## P1 · 月报可能混入示例或其他库的页数

月报排除了示例置信度，但统计页数时会累加当月清单中的成功页数。共用输出目录时，应将当前库真实笔记与示例、其他库和无法归属的历史记录分别统计。以同月两个库各 2 页、示例 3 页验证，单库复盘只应显示本库的 2 页。

证据见 [月报数据来源](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/report.py#L232-L258)、[统计逻辑](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/report.py#L288-L294)和[汇总入口](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/report.py#L387-L394)。

# 版本、测试与交付核对

| 核对项 | 结论与证据 |
| - | - |
| 分支与标签 | 与交接文档一致。当前 feat/goodnotes-compose 为 0a9e145，v0.3.1 指向 e909b14。两者 VERSION 均为 0.3.1。git rev-list --left-right --count main...HEAD 得到 1/1。 |
| 工作树 | 受跟踪文件无改动，7 项未跟踪。15 个测试文件，docs/evidence 下 47 个文件。git ls-files 未列出 .env、真实样本和 .trae 下的文件。 |
| 历史复测 | 12 月 24 日的[本机报告](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/docs/evidence/NoteFlow-v0.3.1-本机复测报告-2026-12-24.md#L3-L5)测的是 8bbe615。[日志](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/docs/evidence/pytest-v031-local.log#L3)为 135 通过、2 跳过。到 e909b14 的 Python 差异只涉及演示页生成脚本。 |
| 当前验证 | git diff --name-only v0.3.1..HEAD 列出 9 个文件。GitHub 对当前完整提交返回 0 条工作流运行、0 条提交状态。此结果仅表示查询未取得证明。 |
| 现有保障 | [归档](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/organizer.py#L478-L551)允许双链或导图失败后继续保存正文。[写盘](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/storage.py#L139-L158)对替换失败有重试。已有[拼页用例](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/tests/test_goodnotes_compose.py#L113-L294)覆盖顺序、重叠、纯色与微小图片。 |

## P1 · 统一命名规则再验证当前分支

[归档代码](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/src/organizer.py#L381-L392)在无文件名提示时先按 60 字符截断。[新测试](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/tests/test_naming.py#L100-L102)要求限制长度，[旧测试](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/tests/test_v03_stage6.py#L136-L164)在非 Windows 上要求 238 和 239 字符的单图标题原样保留。建议明确单图与文档是否共享上限，始终保留完整正文标题。在同一提交上按 [CI 配置](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/.github/workflows/ci.yml)跑 Windows 和 Ubuntu 测试、演示和窗口检查，记录失败、跳过原因与提交号。当前属于静态冲突，尚无实跑失败结论。

## P2 · 交付说明应按版本区分

[README 第 73–75 行](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/README.md#L73-L75)列出的演示页为 139,460 字节，摘要以 74f926ef 开头，与旧版演示压缩包内页面相符。当前仓库和参赛 v0.3.1 附件的演示页均为 141,069 字节，摘要以 b1e6ef5a 开头。对比页工作树的摘要以 b2aa4503 开头，换行规范为 LF 后与 README 的 751dfedc 一致。建议保留 [v0.3.0 历史清单](https://github.com/XueJunHong-X/NoteFlow/blob/0a9e1457efa7f89cc97388def4b2468527f9a564/deliverables/SHA256SUMS.txt#L1-L5)，为新分发包另列校验值。

参赛目录《从这里开始.md》第 12、20、48–49 行仍有旧入口和缺失目录，《提交流程-必读.md》第 5 行所写目录带日期，实际为“提交包-v0.3.1”。建议有对外展示需求时再更新入口。该项不影响日常导入。

# 验收顺序建议

1. 用合成图片、同名不同内容的 PDF 和两个临时笔记库验证隔离、去重与人工批注保护。模拟接口记录调用次数，重复导入同一已完整归档来源应为零次新增调用。历史清单只读检查，不能自动删除、重新扣费或覆盖旧稿。

2. 用三页混合 GoodNotes 和内嵌文字 PDF 验证缺页提示、原序号与补处理。断开后重启监听，未完成项目仍需可见，已完成页面不重复计费。

3. 校对课程索引、双链及复盘统计。换库后确认目标库没有旧库记录，失败或缺页任务可以返回对应来源。

4. 固定候选提交，对齐命名测试后跑双平台验证。另用经本人选定的少量真实课堂笔记测量漏页、公式校对耗时及定位原页是否方便。未经明确选择不上传个人素材。

# 未核实事项

未读取个人密钥、当前配置正文和课堂笔记，未验证本机实际受影响范围、真实识别质量、历史笔记是否损坏、已安装程序与仓库是否同版。未下载发布包，未核实外部演示站点、参赛提交、官方资格或赛道名称。
