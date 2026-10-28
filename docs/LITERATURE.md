# 4.6c 相关工作起点

核查日期：2026-10-28。下列链接均为作者、会议或论文原始来源；这里只建立定位，不声称已经完成课程要求的充分文献调查。没有引用论文中的具体增益数字作为本项目结果。

| 工作 / 核对层级 | 已确认的关联 | 对本项目的影响 |
|---|---|---|
| [STaR: Self-Taught Reasoner — Bootstrapping Reasoning With Reasoning](https://research.google/pubs/star-self-taught-reasoner-bootstrapping-reasoning-with-reasoning/)；作者机构摘要 | 生成推理、用答案正确性选择训练数据并反复学习；还包含给定正确答案的 rationalization 分支。 | 是循环的背景；我们最小方案不带 rationalization，不能声称完整复现 STaR。 |
| [Beyond Human Data: Scaling Self-Training for Problem-Solving with Language Models](https://arxiv.org/html/2312.06585v4)；正文框架与摘要 | ReST-EM 将生成/二元反馈筛选和后续微调迭代组合。 | 是直接算法背景；继续训练、生成数量与候选选择要拆开记录，不把框架当原创。 |
| [DAST: Difficulty-Aware Self-Training on Large Language Models](https://arxiv.org/abs/2503.09029)；摘要 | 已明确讨论困难查询欠采样，包含采样估难、难度相关扩充与 SFT/DPO。 | “自训练偏向容易问题”已有直接相关研究；需比较 task-family 频率与难度分离的诊断价值，而非声称首次发现。 |
| [Better, Faster: Harnessing Self-Improvement in Large Reasoning Models](https://arxiv.org/abs/2605.24998)；摘要 | HSIR 讨论简单题过多与 overthinking，使用 verify-then-exit 等机制。 | 候选预算、停止规则与答案长度可能改变样本分布和成本；本项目要固定/报告这些因素。具体方法与实验仍需精读。 |
| [Is Model Collapse Inevitable? Breaking the Curse of Recursion by Accumulating Real and Synthetic Data](https://arxiv.org/abs/2404.01413)；摘要 | 将数据累积与替换区分，研究其在递归生成训练中的影响。 | 为 retention 消融提供背景；不能将其结论直接外推为“正确性筛选下所有弱任务都被保护”。 |

本项目拟贡献是**受控任务频率/难度下，筛选、训练反馈、数据保留与弱任务表现的分解研究**。这只是拟定定位；新颖性、充分相关工作和是否已有相同设置仍待进一步核查。四个可验证符号任务不能代表数学推理或自然语言任务的全部行为。

## 下一轮阅读要核对什么

- 各工作究竟每题保留几条答案、是否包含纠正/真值答案、如何选择 checkpoint。
- 难度和 task imbalance 是否已独立控制；是否报告 rare/worst task，而不只看总体分数。
- 各轮是否重置模型、保留哪些旧数据；采样数、训练更新与 token 预算是否匹配。
- 筛选后重加权是否有零支持、重复与长度问题；是否有足够接近的比较方法。

在这些细节核实前，proposal 可将方法写为计划与诊断，不写“首次”“已超越”或虚构论文实验设置。
