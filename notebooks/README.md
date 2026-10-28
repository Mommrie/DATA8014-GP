# Colab 入口

[quickstart.zh-CN.ipynb](quickstart.zh-CN.ipynb) 内嵌源码 ZIP 与 SHA 清单，打开 private notebook 需本人仓库权限；runtime 不需 GitHub token 或 MCP。

默认运行离线检查与题目生成。`RUN_MODEL_PROBE=False`，不会自动安装模型依赖、下载权重或启动训练。要跑冻结 LM 可行性 probe 时自行选 GPU、将开关改为 True；该入口尚未做实际 Colab GPU 验证。

最后一个 cell 导出结果、源码快照和 manifest 到 ZIP。VM/GPU 额度与 Drive 权限按账号分别管理。源码/配置变动后执行 `python scripts/build_notebook.py` 更新内嵌快照；`--check` 可检查是否同步。
