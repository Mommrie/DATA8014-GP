# 搭建与运行

**完整课程study入口**：[协议与矩阵](docs/STUDY.md)、[默认不训练的Colab notebook](notebooks/study.zh-CN.ipynb)。先prepare固定协议指纹，再按锁内job运行；完整训练后才评估各轮test。已有任务重验跳过、失败attempt保留、initial cache检查来源；自动报告标明缺失覆盖。与下文早期selection-only pilot分阶段理解。

2026-11-02新增：[扩展题库多轮协议与命令](docs/MULTIROUND.md)、[Colab入口](notebooks/multiround.zh-CN.ipynb)、[两轮实测](artifacts/MULTIROUND-20261102.md)。current/seed15/uniform两轮已GPU核验；新包已本地归档。正式三seed、频率和retention实跑仍待推进。书面交付见[ICLR proposal](proposal/proposal.pdf)。

Oracle训练强度诊断（仅GPU）：

```bash
python code/oracle_diagnostic.py --calibration outputs/calibration-a100-20261028/short/results/calibration-short --paired outputs/paired-a100-20261030/results/paired --config configs/oracle-diagnostic.json --output outputs/oracle-strength-v1
```

该命令只比较预设的Oracle2×2网格，复用既有高LR40步checkpoint，并要求复现其selection分数。两个预算的采样序列嵌套，分别80/320次采样；输出candidate训练题诊断与selection，前者不能当作泛化。后续正式各arm仍须统一训练强度，不逐arm挑最优配置。

共同低学习率复跑使用 `code/paired_update.py` 的显式 `--learning-rate 0.00005`，仍用 `--steps 40` 和同一校准路径。默认不传LR时保留原始3e-4配置，不静默替换历史协议。该低LR版本已在A100实跑，结果见 [训练强度记录](artifacts/STRENGTH-20261030.md)；旧的冻结恢复notebook内嵌旧源码，不包含这个新CLI参数，不能误以为它自动同步。

**2026-10-30更新**：[独立恢复notebook](notebooks/paired-update.zh-CN.ipynb)已在全新Colab A100运行时实跑；归档上传SHA一致、frozen复现、四arm各40 updates全部完成。见 [实测](artifacts/PAIRED-20261030.md)。此前“GPU恢复待验证”“训练未开始”为10-29历史状态；当前尚无正式多轮实验。

**最新实测（2026-10-28）**：Colab A100的seed SFT和单轮pilot已完成，三个更新arm完成，balanced correct因reverse零接受不可满足，test未查看。见 [结果与边界](artifacts/PILOT-20261028.md)。下文搭建阶段的“未运行”描述已由本次实测更新；冻结probe独立入口仍未在GPU单独跑。

在仓库根目录运行以下命令。离线工具只需 Python 3.10+ 标准库；无需模型、GPU、MCP 或账号密钥。

```bash
python -m unittest discover -s code -p "test_*.py"
python scripts/check_repository.py
python scripts/build_notebook.py --check
python code/filtering.py generate --output outputs/questions-v1.jsonl --per-cell 64 --seed 801415
python code/filtering.py illustrate --output outputs/mechanism-v1.json
```

默认生成 1,536 道程序任务，覆盖 train/selection/test × 四任务 × 两档输入难度。题目 ID 不跨 split 重复；pilot 再在 train 内划分 seed 监督与后续候选池，保存实际 ID。解析示例是手设接受率的选择恒等式，不能当成模型实验。

## 审计真实候选

```bash
python code/filtering.py audit --questions outputs/questions-v1.jsonl --candidates outputs/candidates-v1.jsonl --output outputs/audit-v1.json
```

候选格式与 verifier 见 [code](code/README.md)。该命令只允许 train 候选进入训练筛选统计，holdout、重复候选或不合法元数据会报错；失败输出保留在分母里。默认没有 candidates 文件，需要实际生成或提供数据。

## 可选：冻结语言模型生成检查

先使用 GPU，并在独立环境或 Colab 安装可选依赖，保留其 torch/CUDA：

```bash
python -m pip install -r requirements-model.txt
python code/lm_probe.py --questions outputs/questions-v1.jsonl --config configs/probe.json --output outputs/probe-v1
```

它在 train 中每个 task/difficulty 单元抽 8 题，共 64 个候选，加载固定 revision 的 Qwen2.5-0.5B，**不更新参数**。这是未经本项目 seed SFT 的 cold-start 格式/吞吐检查，不能当成正式 self-training baseline、学习提升或任务难度已确认的证据。若接受率全 0，下一步先检查格式并建立平衡 seed SFT，不堆更多轮次。

输出目录必须不存在。目录包含候选 JSONL、按任务分组的正确率与输入/生成 token 计数、筛选审计、配置副本和 run.json。原始生成保留，未通过格式检查也算失败；不截取解释中的某个数字来凑正确答案，不执行生成文本。

run.json 的 complete/failed 状态区分完整和中断运行。模型下载、生成和评估失败时会留下失败状态，不把半轮结果当完整结果。输入超过配置长度会停止，不静默截断题目。Token 日志是生成成本，尚无训练曝光或 loss-token 日志。

## Colab 与组员复现

打开 [中文 notebook](notebooks/quickstart.zh-CN.ipynb)，private 仓库访问仍需本人的 GitHub 授权；也可下载 notebook 后自行上传 Colab。源码内嵌，runtime 不需要 GitHub token。默认运行只做数据与工程检查；GPU 和模型下载由 RUN_MODEL_PROBE 开关启用。运行后导出 ZIP，包含结果、源码快照与 SHA 清单。

如需在新环境重新运行，使用新的 RUN_DIR；不要把 Colab 临时磁盘当长期存储。组员新账号首次访问、实际 GPU 分配和真实 Qwen probe 仍待验证。

## 当前验证边界

本轮新增 trainer 的16项标准库检查通过；随机微型 CPU 模型完成4次更新，验证序列等权 loss、prompt mask、参数更新与曝光日志。不代表 LoRA/Qwen 的真实 GPU 验证。

标准库检查、打包展开/导出，以及随机微型CPU检查分别记录；真实Qwen seed SFT和一轮pilot已在A100完成并核验，正式多轮仍未运行。随机微型模型不能代替GPU实测结果。

## 一轮 GPU pilot

### 从已校准短域checkpoint做同池四对照

```bash
python code/paired_update.py --calibration outputs/calibration-a100-20261028/short/results/calibration-short --output outputs/paired-v1 --steps 40
```

需要GPU与原归档中的adapter；不重新训练seed，不重新生成候选。恢复后先要求frozen selection复现校准的62.5% macro与各任务分数，再从同一adapter独立加载四arm。严格校验adapter哈希、候选ID和分区隔离。本地输入校验通过；2026-10-29自动上传未落盘，实际四arm训练尚未开始。用户已确认扩展文件URL权限开启，根因待核对；下一次先检查浏览器/runtime连接，必要时手动上传，不重复要求改权限。

独立恢复入口：[paired-update.zh-CN.ipynb](notebooks/paired-update.zh-CN.ipynb)。源码内嵌，默认RUN_PAIRED=False；先向Colab文件面板上传校准合并ZIP，再执行源码展开/检查、开启RUN_PAIRED。成功或失败均生成新结果ZIP，从文件面板下载；此恢复notebook已做本地静态检查，实际GPU恢复流程仍待验证。

训练优先在 Colab，本机不下载 Qwen 或训练正式模型。

首轮后的初始化校准命令（同样只在GPU环境）：

```bash
python code/calibrate.py --questions outputs/questions-v1.jsonl --config configs/calibration.json --output outputs/calibration-v1
```

原长度未满足最低候选通过数时，另开长度探索：`--config configs/calibration-short.json --output outputs/calibration-short-v1`。仅reverse/sort改成3–4 / 5–7字符，新增字符串train与selection，排除所有原ID；数字/计数任务保持原分区。不能将长度变化后的macro提升当成同一评估集的能力提升，也不能混用两个域的候选池。

它保留原seed256题、候选128题和selection64题，比较256/1024题各480 updates；1024题包含原256题，新增题排除整个原题库的ID。模型从同一base/LoRA初始化独立训练；480步的随机采样序列并非原120步运行的逐步续训，不宣称完全相同的优化轨迹。额外报告固定32道seed题的诊断准确率，标记为训练题，不冒充泛化。没有自训练更新或test评估。输出新目录中的run.json、partition、完整questions、tokenization、训练/selection/candidate记录及adapter。

1. 将 [中文 notebook](notebooks/quickstart.zh-CN.ipynb) 上传到 Colab（文件 → 上传笔记本），在运行时设置中选择 **T4 GPU 或更高**。
2. 执行源码展开与第 1 节离线检查。第 2 节 `RUN_MODEL_PROBE` 保持 False。
3. 第 3 节设 `RUN_PILOT=True`，执行该单元。只在 Colab 安装 `requirements-pilot.txt`；训练在新的 Python 子进程中运行。
4. 完成或出错后执行第 4 节导出，下载 ZIP 留存并交回分析；包含 adapter、候选、selection 输出、训练曝光、运行状态、源码与哈希。

命令行等价操作（仅 GPU 环境）：

```bash
python -m pip install -r requirements-pilot.txt
python code/pilot.py --questions outputs/questions-v1.jsonl --config configs/pilot.json --output outputs/pilot-v1
```

默认 seed=15，每任务/难度单元分出32个 seed题与16个候选题，共256个监督题与128个候选题；selection 每单元8题，共64题。冷启动评估后训练平衡 seed LoRA（120 updates），保存初始 adapter。oracle、unfiltered、pooled correct、balanced correct 均从该 adapter 独立加载，使用同一候选池，各40 updates。冻结初始 adapter 的 selection 分数作为 frozen 参照。每次训练重置 optimizer；micro batch=2、累积=4；LoRA r=8/alpha=16，q_proj/v_proj，float32，无量化。

Loss 对每个回答序列（含 EOS）先做 token 平均，再对序列平均，prompt/padding 不进 loss。balanced correct 对任务做严格等次数的有放回抽样；某任务零接受时标记 infeasible，不补真值。空池不更新。训练日志记录实际样本/answer token曝光、唯一题数、重复比例、耗时；生成成本分开记录。**只对齐更新数与有效 batch，并未强制对齐回答 token 总数**，正式协议需根据 pilot 再决定 token 成本控制。

本轮不查看 test，不做偏斜频率、历史保留或多轮反馈，不宣称统计结论。保留完整输出与失败 run.json；已有输出目录拒绝覆盖。中断不支持续训，从第1节建立新 run；先导出 partial 结果。首次A100 pilot耗时218.27秒，完整数据见实测记录；其他GPU的吞吐仍待核对。
