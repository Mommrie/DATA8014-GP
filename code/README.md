# 代码与扩展入口

- `study.py`：冻结源码/参数/bank/矩阵；核验initial cache、权重链和采样；四轮完整训练后解码所有保存轮次test；按job恢复，保留失败。
- `study_report.py`：coverage、全部轮次CSV、同seed配对差、sample SD与缺失seed、成本、PNG/PDF曲线。`test_study.py`增加7项研究边界检查，总31项。见[Study指南](../docs/STUDY.md)。

- `multiround.py`：容量检查与独立扩展bank、每arm逐轮自身生成、三训练seed初始化、固定频率、三retention和实际曝光；[协议](../docs/MULTIROUND.md)。`test_multiround.py`增加4项关键协议检查，总24项。当前仅current/seed15/uniform两轮完成GPU验证；test保持不解码。

- `filtering.py`：程序题生成、最终答案 verifier、候选筛选统计和解析示例。
- `lm_probe.py`：可选冻结 causal LM 生成检查，不训练参数。
- `pilot.py`：seed/candidate 隔离、回答序列等权 loss、平衡 seed LoRA、四 arm 独立分叉、一轮 selection 评估与曝光日志；需要 GPU，已在A100完成首轮实跑，balanced因零接受不可满足。
- `test_pilot.py`：split 隔离、零接受不可满足、严格等任务曝光、答案 mask 与错误计分检查。
- `calibrate.py` / `test_calibration.py`：在固定原候选/selection题目上比较256题与1024题的seed监督，各480 updates；额外监督排除原题库全部ID，另报训练题诊断与token切分。只做探索性初始化校准，不更新自训练arm。
- `paired_update.py`：恢复已校验的短域adapter与128个固定候选，重新评估frozen并要求复现校准分数；四arm独立重载同一adapter，各40 updates，只看相同selection。拒绝种子泄漏、错误adapter或候选池变更；不是多轮反馈实验。
- `oracle_diagnostic.py` / `test_oracle_diagnostic.py`：固定Oracle数据的预设2×2训练强度诊断（LR3e-4/5e-5，10/40 updates），80样本为320样本采样序列前缀；复用并复现已核验的高LR40步checkpoint，额外报告候选训练题准确率，不当成泛化分数。
- `test_filtering.py` / `test_probe.py`：离线数学、数据划分、解析、抽样与失败条件检查。

运行命令见 [BUILD](../BUILD.md)。`filtering.py` generate/audit/illustrate 的输出路径必须不存在；LM probe 使用全新的输出目录。

## 数据与验证

任务为 reverse、sort、add、count。字符任务 easy 长度 5—7、hard 10—14；加法操作数分别是 0—99 与 100—9999。难度是设计档位，尚未在真实模型上确认。Prompt 不含 target；答案由程序计算。完整 task+input 的 SHA 是 prompt_id，不跨 train/selection/test 重复。

字符答案仅去外围空白后 exact match；整数答案只接受独立非负十进制整数，可有前导零。解释、空输出和错误格式不通过。检查的是最终答案，不证明推理过程正确。未来支持 CoT 必须另定义协议。

## 候选 JSONL

每条含非空 `arm`、整数 `seed`、非负整数 `round`、`prompt_id`、非空字符串 `candidate_id`、字符串 `prediction`。Task/difficulty/真值从题库读取，不信任候选自己声明的 correct；同一 arm/seed/round/prompt/candidate 重复会报错。

Audit 按 task/difficulty 报 generated、accepted、接受率、筛选前后份额、唯一题目 coverage，并分别报 task 级与 task+difficulty 级 TV。多候选按候选计数，同时保留 unique coverage；零通过时接受份额/TV 为 null，不伪造均匀分布。这是候选审计，**不是训练曝光或 token 权重**。

冻结 probe 加载公开模型或本地目录，关闭 remote code；配置保存固定 revision、生成种子和解码参数。该 probe 只支持 train 单元的可行性抽样，不把 holdout 混进训练池。pilot 新增一轮 trainer 与 selection evaluator；正式多轮、test 协议、偏斜频率与 retention 仍待实现。
