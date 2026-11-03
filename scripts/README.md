# 工具

- `render_study_figures.py --summary <已核验summary.json> --output <新目录>`：只从锁定汇总绘图，图题标实际seed ID、n=1不画SD带；原始训练/评价源码和归档图不覆盖。

- `build_study_notebook.py`：构建协议锁/test/台账/报告入口，默认不训练；`check_repository.py`同时核对三类源码快照。
- `archive_study.py --study <study目录> --output <新目录> [--analysis <报告目录>]`：元数据/initial/各job分包，流式SHA与index，避免重下全部权重。
- `verify_study_archive.py --archive <ZIP> --sha256 <已知SHA> --output <新目录> --calibration <原calibration目录>`：验证完整包、冻结源码及成功job的训练/test记录。单包限500MB；更大研究用分包。分包恢复可调用`unpack`逐个按index核验，然后`--study <恢复的study目录>`重算。

- `build_multiround_notebook.py`：构建[多轮Colab快照](../notebooks/multiround.zh-CN.ipynb)，默认不训练。
- `verify_multiround.py <结果目录> <code目录> <原calibration目录>`：重算全部轮次selection/audit、retention与准确采样schedule、样本/token曝光及权重SHA；浮点比例容差1e-12。
- `verify_strength.py <已展开目录>`：10-30合并包的指标/曝光/权重复核；依赖相邻已核验的`outputs/paired-a100-20261030/results/paired`高LR完整归档。可用`<ZIP> <新目录>`先按预期SHA和manifest解包。

- `python scripts/verify_calibration.py <合并ZIP路径> <新输出目录>`：校验预期归档SHA、内外层manifest/源码/结果，重算selection、候选audit及曝光，检查三份adapter不同；复制展开到新目录，保留下载原件。

在仓库根目录运行：

- `python scripts/check_repository.py`：源码、JSON、文档链接与 notebook 同步检查。
- `python scripts/build_notebook.py`：从明确的文件清单重建 Colab notebook；`--check` 只检查。
- `python scripts/smoke_local_model.py`：可选随机微型 GPT-2 CPU 集成检查，需要本机 torch/transformers/tokenizers；不联网下载模型，不是研究结果。
- `python scripts/smoke_pilot.py`：随机微型 CPU 模型4次更新，检查序列等权 loss、prompt mask、参数更新及曝光日志；不下载模型，不验证 LoRA/Qwen GPU 效果。

默认仓库检查和标准库单元检查不导入 torch，不要求 GPU。pilot 另用 `requirements-pilot.txt`，只在 Colab 安装 PEFT 与运行正式模型，GPU路径已在A100首轮实跑并核验。
