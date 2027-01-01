# NoteFlow 智能体入口

接手导入、识别、归档、复盘或 v0.4.0 任务时，先读 [项目记忆](docs/agent-memory.md)。查复现数据和可运行的合成用例，读 [分支验证记录](docs/evidence/agent-memory-repro.md)。这份交接记录随 `docs/agent-memory` 分支保存。

- 先核对用户本轮目标、当前分支、提交号和未提交改动。主线、Goodnotes 拼接、两种 M1 实现有差异。根据目标代码复测，避免用一个分支的结果代表另一个分支。
- 在用户授权范围内按任务编号工作。未指定顺序时，先核查 **NF-01 人工修改保护**，再做 **NF-02 原页完整性** 和 **NF-03 内嵌 PDF**，之后处理 **NF-04 增量更新**。仅要求评估或写文档时不改产品代码。
- 复现使用隔离临时库、合成文件、假密钥和模拟服务。保留用户原稿和已有改动，禁止将个人笔记、真实配置、密钥、运行目录纳入提交。未确定归属的文件不能直接覆盖或清理。
- 交接时列明任务编号、目标提交、变更、测试结果和残余风险。只有验收条件在对应版本上通过后才标记已验证。项目记忆中的建议不自动授权发布、合并或发送个人文件。

在其他分支上读取最新记忆，无需切换当前工作区。在本仓库根目录执行以下命令。

```sh
git fetch origin refs/heads/docs/agent-memory:refs/remotes/origin/docs/agent-memory
git show origin/docs/agent-memory:AGENTS.md
git show origin/docs/agent-memory:docs/agent-memory.md
git show origin/docs/agent-memory:docs/evidence/agent-memory-repro.md
```
