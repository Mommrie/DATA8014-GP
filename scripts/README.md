# 工具

在仓库根目录运行：

- `python scripts/check_repository.py`：源码、JSON、文档链接与 notebook 同步检查。
- `python scripts/build_notebook.py`：从明确的文件清单重建 Colab notebook；`--check` 只检查。
- `python scripts/smoke_local_model.py`：可选随机微型 GPT-2 CPU 集成检查，需要本机 torch/transformers/tokenizers；不联网下载模型，不是研究结果。

默认仓库检查和标准库单元检查不导入 torch，不要求 GPU。依赖安装仅服务于可选 frozen LM probe；真实 LoRA trainer 尚未实现。
