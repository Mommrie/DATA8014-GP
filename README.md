# DATA8014 Group 15 · 4.6c

**正式实验已于 2026-11-14 完成并核验 27/27 项**（核心 6/6、频率轮换 9/9、保留策略 12/12）。首轮正确性筛选可以放大或抵消任务偏斜。第四轮相对未筛选自训练，pooled correct 在四种偏斜设置下的低频任务平均准确率提升 5.34–7.16 个百分点（三个训练 seed 的配对均值）。

[结果与校验包](artifacts/final-study/README.md) · [主结果表](artifacts/final-study/RESULTS.md) · [最终展示提纲](docs/FINAL-PRESENTATION.md) · [最终报告结构](docs/FINAL-REPORT-OUTLINE.md)

## 框架与历史阶段

**课程项目完整运行框架（11-02续）**：[Study指南](docs/STUDY.md)、[课程要求对照](docs/COURSE-CHECKLIST.md)、[Colab入口](notebooks/study.zh-CN.ipynb)。新增冻结协议/test入口、27项矩阵、initial cache、失败保留与恢复、coverage/配对统计/成本/曲线和分包归档；31项离线检查通过。实际运行覆盖以study报告为准，不能把框架与计划矩阵记为实验全部完成。[自检记录](docs/FRAMEWORK-REVIEW-20261102.md)、[展示提纲](docs/PROPOSAL-TALK.md)、[final写作结构](docs/FINAL-REPORT-OUTLINE.md)、[贡献与AI使用记录](docs/CONTRIBUTIONS.md)。

**验收通过**：[三项四轮GPU/test与本地归档](artifacts/STUDY-20261102.md)。当前3/27项完成（core1/6、rotation0/9、retention2/12）；重复执行重验跳过。75.3MB完整包、475结果文件、35权重及报告重算通过。Test已在协议锁后解码；下方旧“test未查看”仅为对应历史阶段。当前proposal已同步此状态，仍保持3页正文+1页refs。

**2026-11-02最新**：[正式proposal PDF](proposal/proposal.pdf)已按ICLR2027排版，正文3页+参考文献1页，覆盖Guidelines §5，列明两位成员，未提交。[多轮框架](docs/MULTIROUND.md)已完成A100 seed15/均匀频率/两轮验证，新selection512题；frozen57.42%，两轮后Oracle64.45%、unfiltered58.40%、pooled/balanced均63.09%。见[完整证据](artifacts/MULTIROUND-20261102.md)。24项离线检查通过，94个新结果文件与8份权重已本地核验；10-30下载亦已在用户自定义系统Downloads找到并完整归档。当前无正式三seed/偏斜频率/retention/test结论。

**Does correctness filtering amplify task imbalance during self-training?**

研究正确性筛选怎样改变自训练数据的任务构成，以及多轮训练、任务频率/难度和数据保留会怎样影响弱任务。**A100首轮pilot已完成并核验**：有真实seed SFT与单轮更新结果，尚无正式多轮结论。见 [实测记录](artifacts/PILOT-20261028.md)。

## 早期 pilot 和运行入口

**10-30追加训练强度诊断**：Oracle的LR/步数2×2网格完成；共同改为5e-5、40步后四arm复跑完成，Oracle65.625%、unfiltered56.25%、pooled59.375%、balanced60.9375%，frozen62.5%。Pooled/balanced保住reverse初始3/16，但balanced仅比pooled多对1题，不是有效性证明。见 [完整诊断](artifacts/STRENGTH-20261030.md)。高LR原始包已本地核验；新合并包待保存核验。下一步扩大独立数据和seeds，不继续在64题上无上限调参。

**2026-10-30最新**：新Colab A100连接、上传与checkpoint恢复成功，frozen分数精确复现；同池四arm单轮全部完成并在Colab独立核验。四个训练arm的macro均低于frozen，balanced未改善本轮弱任务。见 [结果及边界](artifacts/PAIRED-20261030.md)。完整新结果ZIP待本地保存核验；先检查继续训练强度与样本覆盖，再锁定正式多轮。

2026-10-29收尾：校准合并包已完整本地复核；同池四arm恢复入口已搭建，**四arm实际训练尚未开始**。新Colab运行时的自动上传未落盘，用户确认扩展文件URL权限已开启，连接是否断开仍待核对。今晚已停止排查；下次先确认连接，不默认归因为权限。

首轮后的三项seed校准已完成：原长度增加steps/题目仍未达候选池门槛；较短reverse/sort域通过数为12/14/29/27，已形成可用初始化起点。见 [校准记录](artifacts/CALIBRATION-20261028.md)。完整合并ZIP已于10-29完成本地核验，未开始正式多轮。恢复用 [独立四对照notebook](notebooks/paired-update.zh-CN.ipynb)，不依赖旧scratchpad变量。

**首轮pilot已在Colab A100实跑**：同seed LoRA分叉；三个更新arm完成，balanced correct因reverse零接受不可满足。只看selection，test未查看。新运行步骤见 [GPU pilot](BUILD.md#一轮-gpu-pilot)，下一步先校准弱任务初始能力。

- [Proposal、timeline 与 TODO](PROPOSAL.md)：原问题、假设、对照、预算和待办。
- [中文运行指南](BUILD.md)：本地离线检查、候选审计、可选 LM 生成与结果文件。
- [中文 Colab 入口](notebooks/quickstart.zh-CN.ipynb)：内嵌可校验源码，默认只做离线工程检查。
- [相关工作](docs/LITERATURE.md)、[课程要求](docs/COURSE.md)、[队友扩展](docs/EXTENDING.md)。
- [当前运行状态与验收](artifacts/STUDY-20261102.md)：四轮验证、归档核验和后续任务；[Study指南](docs/STUDY.md)说明恢复方式。本机交接记录留在本地。

## 目录

| 目录 | 内容 |
|---|---|
| [code](code/README.md) | 四类符号任务、最终答案检查、筛选审计与冻结 LM 可行性 probe |
| [configs](configs/README.md) | 小规模 probe 配置；不是正式多轮研究配置 |
| [notebooks](notebooks/README.md) | Colab 源码快照、运行与导出 |
| [scripts](scripts/README.md) | 打包、仓库检查与可选微型模型集成检查 |
| [artifacts](artifacts/README.md) | 解析示例、工程验证与已核验的首轮GPU pilot摘要 |
| [docs](docs/README.md) | 课程要求、文献与扩展说明 |

## 一起使用

每位组员使用自己的 GitHub 与 Colab 账号；GitHub 权限不共享 GPU 额度或 Drive 文件。较大改动可以开分支讨论，小修改按组内习惯同步即可。运行结果用不同目录保存，重要输出及时导出。

仓库只包含可共享的代码、配置和项目说明；原始课程 PDF、投标文件、成员行政信息、权重和本机备份留在仓库外。最终书面提交仍须按课程要求列出全体成员、真实贡献与工具使用。
