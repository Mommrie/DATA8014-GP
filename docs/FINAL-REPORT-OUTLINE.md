# 最终报告写作结构

按 ICLR 2027 模板，正文最多 9 页，参考文献不计、附录不限。研究已完成 27/27 项。主文先回答训练组成如何变化，再回答低频任务准确率如何变化。[主结果表与图注提示](../artifacts/final-study/RESULTS.md)

1. **问题与动机**：固定生成机会下，正确性筛选是否改变任务影响；区分选择、曝光和学习反馈。
2. **相关工作**：STaR/ReST-EM、DAST、递归生成数据与retention；说明范围差异和不声称的新颖性。
3. **协议与任务**：模型revision、初始化/LoRA/loss、有限域采样、数据隔离、固定频率/难度、失败规则；给出protocol-lock SHA。
4. **主结果**：core的每seed及均值/sample SD；所有round的macro、worst、逐task和预定义rare；固定deployment权重；列明缺失和不可满足arm。
5. **组成与反馈**：proposal→accepted→sampled→loss tokens；首轮同池与后续arm-specific的区别；用paired比较解释可能原因，不把不同信息量对照直接当纯因果效应。
6. **频率身份和retention**：rotation验证范围；current/cumulative/replay的更新/样本/token/重复/来源年龄/成本；监督差异与失败场景。
7. **讨论与限制**：支持和否定假设的证据、固定数据split、三seeds有限性、短答案checker不证明推理、符号小模型外推限制；分析探索与锁后test边界。
8. **复现、贡献、AI工具**：仓库版本/源码manifest、notebook、归档核验命令、实际成员贡献与真实AI帮助。

## 自动产物到写作的对应

- `REPORT.md` / `summary.json`：coverage、固定末轮表、所有轮次聚合和paired effects。先检查missing seeds，再写均值。
- `per-seed-round.csv`：逐seed/task结果、接受数、曝光、重复、训练/生成成本。第一轮shared生成不能按arm重复加物理成本。
- `curves-*.png/.pdf`：固定round宏平均和最弱任务曲线，图题明确observed n/计划3seeds。
- `evaluation.json`：完整task×difficulty指标、每个test预测文件和checkpoint SHA。
- `events.jsonl` / `suite.json`：冻结、test访问、失败与重试；不能只选成功轨迹。

建议正文以首轮组成表、末轮配对效果表和 uniform、主偏斜的准确率轨迹为核心。附录保留全轮次、全部旋转和资源成本。频率轮换改变低频任务的身份，保留策略只覆盖均匀和主偏斜。多个轮次与测试题共享相应的训练 seed，分析以三个独立训练 seed 为单位。

- 组成分析正文使用[首轮机制图 PDF](../artifacts/final-study/round1-mechanism.pdf)。
- 主结果附录接入[逐 seed 配对表](../artifacts/final-study/PAIRED-BY-SEED.md)。
- 保留策略正文引用[平衡、保留与训练预算分析](../artifacts/final-study/BALANCING-AND-RETENTION.md)，完整比较表放附录。
