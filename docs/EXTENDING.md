# 队友怎样继续扩展

可以从一项小改动开始：增加任务、比较生成参数、完善结果汇总，或实现 seed SFT 与一轮自训练。较大改动先讨论实验要回答什么，避免同时改任务分布、筛选、模型和训练预算。

## 增加符号任务

`code/filtering.py` 的 TASKS、target、generate、correct，以及 `code/lm_probe.py` 的抽样/汇总使用固定四任务。新增任务时一起更新任务列表、可控难度、题目 ID、独立 split、真值与验证规则；加入手算可核对的例子。不要用模型自报“正确”替代 verifier。

## 更换模型与输出协议

复制 `configs/probe.json` 到新配置，固定 model_name/revision，检查 tokenizer、输入长度和 decode。当前是未经项目 SFT 的 base causal LM，直接输出最终答案，没有 chat template 或 CoT 解析。换 instruction 模型须明确模板；不要悄悄加入任务答案提示，或从长解释里挑一个碰巧正确的数字。

`lm_probe.py` 目前每个 train task/difficulty 单元取固定上限，保存一个候选；它不是任意频率 proposal sampler，也不支持 adapter 加载。若加入 LoRA、k>1、频率配额或正式 test evaluator，补齐配置和日志，再在新 run 中验证。

## 实现训练的下一步

`code/pilot.py` 已实现下列单轮流程，已在Colab A100验证。先根据首轮结果校准弱任务初始能力，再加偏斜频率、多轮与历史保留。当前回答序列等权、记录实际 token 曝光，只匹配 updates/batch，未强行匹配 token 总数。

1. 在 train 内隔离初始 seed SFT 与后续候选池，保存 ID；固定 heldout。
2. 实现真正按回答计算的 loss，决定序列等权或 token 等权并记录，mask 掉 prompt。
3. 同 seed 的各 arm 从同一个初始 checkpoint 分叉。更新预算、候选成本和实际训练曝光分开记。
4. 加入 oracle continued SFT、unfiltered、pooled correct、task-balanced correct；零接受任务和重复重采样要显式处理。
5. 一轮跑通保存/恢复/评价后，再固定多轮与三 seeds，不先启动大量任务。

生成输出可能很短，接受率也可能为零。先检查数据、格式与初始能力；没有训练和 heldout 证据前，不把 probe 的 accuracy 当研究结论。需要完整设计时看 [PROPOSAL](../PROPOSAL.md)。
