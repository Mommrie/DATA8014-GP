# 配置

[probe.json](probe.json) 是冻结 Qwen2.5-0.5B 的 64 题可行性配置：固定模型 commit、train 单元抽样和解码参数。不是训练、多轮或正式统计方案。

默认需要 CUDA；微型本地模型集成检查才显式允许 CPU。修改模型时同时核对 revision、tokenizer 和输入长度，不将两个不同模型的候选混成一次运行。正式 LoRA/SFT、task-frequency 与 retention 配置待 pilot 后固定。
