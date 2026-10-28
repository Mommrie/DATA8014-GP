# 搭建与运行

在仓库根目录运行以下命令。离线工具只需 Python 3.10+ 标准库；无需模型、GPU、MCP 或账号密钥。

```bash
python -m unittest discover -s code -p "test_*.py"
python scripts/check_repository.py
python scripts/build_notebook.py --check
python code/filtering.py generate --output outputs/questions-v1.jsonl --per-cell 64 --seed 801415
python code/filtering.py illustrate --output outputs/mechanism-v1.json
```

默认生成 1,536 道程序任务，覆盖 train/selection/test × 四任务 × 两档输入难度。题目 ID 不跨 split 重复；train 还需在正式 SFT 前划分 seed 监督与后续候选池，这一步尚未实现。解析示例是手设接受率的选择恒等式，不能当成模型实验。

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

标准库检查、打包展开/导出，以及可选的随机微型 causal LM CPU 集成检查分别记录。随机微型模型仅验证真实 generate→保存→审计通路，不代表预训练 Qwen 的效果。当前未运行 4.6c 真实 Qwen GPU probe、seed SFT 或多轮训练。
