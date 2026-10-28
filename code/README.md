# 代码与扩展入口

- `filtering.py`：程序题生成、最终答案 verifier、候选筛选统计和解析示例。
- `lm_probe.py`：可选冻结 causal LM 生成检查，不训练参数。
- `test_filtering.py` / `test_probe.py`：离线数学、数据划分、解析、抽样与失败条件检查。

运行命令见 [BUILD](../BUILD.md)。`filtering.py` generate/audit/illustrate 的输出路径必须不存在；LM probe 使用全新的输出目录。

## 数据与验证

任务为 reverse、sort、add、count。字符任务 easy 长度 5—7、hard 10—14；加法操作数分别是 0—99 与 100—9999。难度是设计档位，尚未在真实模型上确认。Prompt 不含 target；答案由程序计算。完整 task+input 的 SHA 是 prompt_id，不跨 train/selection/test 重复。

字符答案仅去外围空白后 exact match；整数答案只接受独立非负十进制整数，可有前导零。解释、空输出和错误格式不通过。检查的是最终答案，不证明推理过程正确。未来支持 CoT 必须另定义协议。

## 候选 JSONL

每条含非空 `arm`、整数 `seed`、非负整数 `round`、`prompt_id`、非空字符串 `candidate_id`、字符串 `prediction`。Task/difficulty/真值从题库读取，不信任候选自己声明的 correct；同一 arm/seed/round/prompt/candidate 重复会报错。

Audit 按 task/difficulty 报 generated、accepted、接受率、筛选前后份额、唯一题目 coverage，并分别报 task 级与 task+difficulty 级 TV。多候选按候选计数，同时保留 unique coverage；零通过时接受份额/TV 为 null，不伪造均匀分布。这是候选审计，**不是训练曝光或 token 权重**。

冻结 probe 加载公开模型或本地目录，关闭 remote code；配置保存固定 revision、生成种子和解码参数。当前只支持 train 单元的可行性抽样，不支持把 holdout 混进候选训练池。后续正式 evaluator 和 trainer 仍需实现。
