# 框架检查记录（2026-11-02）

范围为本轮新增的study执行器、协议锁、test入口、报告和归档，以及multiround的initial cache/arm选择/权重链。按code-review技能的正确性、边界、资源、GPU纪律、复现与日志清单检查；属于同一助手的自检，不冒充独立人工或另一审稿人的审查。

## 结论和等级

静态与31项离线测试、准备/空矩阵报告/分包恢复通路未发现P0阻断问题。GPU路径以实际study日志和归档核验为准，不凭静态通过宣称全部27项实验完成。此记录不承诺代码无缺陷。

- **P0（未发现已证实阻断项）**：核对初始监督与候选/holdout隔离、锁定参数检查、权重链、retention来源、测试ID覆盖、零支持终止与缺失保留。
- **P1（控制机制已落实）**：同seed不同条件只复用签名匹配的initial；test在完整训练及复核后解码；同锁拒绝改源码/题库；按seed配对，n=1不填SD，missing不当零；失败attempt保留，test阶段失败不强制重训；lease防同目录重复执行。
- **P2（使用限制，文档已说明）**：报告是描述统计，三seeds并非独立数据集；同锁提供工程追溯，不是外部预注册；完整研究未完成时必须报告coverage；中断轮次无optimizer级续训保证；跨GPU/依赖版本不保证逐bit相同。

## 可复核位置

- `code/study.py`：prepare/load_lock冻结协议；audit_training重算采样/retention/曝光及权重链；evaluate/verify_evaluation核对所有保存轮次的test；execute执行与恢复。
- `code/multiround.py`：initial_signature/cached_initial验证初始权重来源；run保持各arm自己的checkpoint、零支持规则及实际预算。
- `code/study_report.py`：rows_for保留失败和缺失；aggregate/paired只用匹配seed；report先给coverage，physical cost按真实文件去重。
- `code/test_study.py`：覆盖27项矩阵、锁篡改、rare/deployment定义、错误cache、seed配对、缺失与超参变更。
- `scripts/archive_study.py` / `verify_study_archive.py`：流式SHA/CRC读取、文件清单、路径/链接检查、不替换不同内容、冻结源码对照及重新计算指标。

## 记录边界

31项检查在本地与Colab均通过；准备27项矩阵、0/27报告和metadata分包恢复已在本地验证。后续GPU任务和完整下载结果见study产物；不能用本页替代其原始证据。主实验源码在GPU启动前冻结，文档和归档工具的补充不改变已锁定的训练/评价实现。
