# 配置

- [study.json](study.json)：6项core、9项身份rotation、12项retention；固定deployment weights、rare定义、全部round评价和失败解释。配置27项不代表已实跑；运行时使用不可改的protocol-lock与台账。

- [multiround.json](multiround.json)：扩展selection可行性v2，最多4轮、每轮512候选、selection/test各512、LR5e-5/40updates、三训练seed与频率候选。当前只完成seed15/uniform/current两轮，不是已经冻结并完成的确认实验；test入口尚待显式协议锁定。

[oracle-diagnostic.json](oracle-diagnostic.json)：Oracle-only、seed15，学习率3e-4/5e-5×10/40 updates的小网格；同一初始adapter、Oracle真值、候选与selection。高LR40步复用四对照归档权重，其余三条件独立训练。选择集已反复查看，明确标探索；不按各arm分别调参、不看test，不称找到全局最优。

[calibration-short.json](calibration-short.json)：原长度校准仍未解决reverse后，单独探索reverse/sort长度3–4、5–7；1024 seed题、480 updates。字符串候选和selection重新生成，并排除原题库及扩充题库全部ID；add/count分区保持相同。新域macro不能直接与原长度macro比较；不做test评估。

[calibration.json](calibration.json)：首轮pilot后的两条件初始化校准，固定原模型/revision/LoRA/输入输出协议/selection/候选，分别256或1024 seed题，各480 updates。预先设候选池最低每任务4个正确答案作为可用性门槛，不把达到门槛等同正式协议锁定。额外seed随机种子801416，不查看test。

[pilot.json](pilot.json) 是一轮 GPU 可行性配置：256 seed题、128候选题、64 selection题，120 seed updates 与每 arm 40 updates。均匀频率、k=1 greedy，同一池用于四个对照；已在A100实跑并归档；balanced因零接受不可满足，不是正式多轮研究配置。

[probe.json](probe.json) 是冻结 Qwen2.5-0.5B 的 64 题可行性配置：固定模型 commit、train 单元抽样和解码参数。不是训练、多轮或正式统计方案。

默认需要 CUDA；微型本地模型集成检查才显式允许 CPU。修改模型时同时核对 revision、tokenizer 和输入长度，不将两个不同模型的候选混成一次运行。正式 LoRA/SFT、task-frequency 与 retention 配置待 pilot 后固定。
