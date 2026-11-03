# Colab 入口

- [study.zh-CN.ipynb](study.zh-CN.ipynb)：课程study入口；恢复、31项检查、冻结矩阵、显式选择锁内job、test、报告和完整导出。默认不训练；验证批次3jobs不代表27项完成。更改源码后用`python scripts/build_study_notebook.py`重建，在同一锁下不允许改训练/评价实现。

- [multiround.zh-CN.ipynb](multiround.zh-CN.ipynb)：2026-11-02扩展题库多轮源码快照，恢复10-30合并包中的原始seed adapter。默认不训练；显式开启后seed15/uniform/current两轮。24项本地检查，A100两轮已通过；[实测](../artifacts/MULTIROUND-20261102.md)。用`python scripts/build_multiround_notebook.py`重建此快照。

2026-10-30：独立恢复入口已在新A100实跑，两个输入文件上传与归档SHA校验通过；frozen精确复现，四个单轮对照完成。下述10-29“实际GPU恢复待验证”现已完成。结果与下载状态见 [四对照记录](../artifacts/PAIRED-20261030.md)。

- [paired-update.zh-CN.ipynb](paired-update.zh-CN.ipynb)：2026-10-29收尾保存的独立恢复入口，内嵌当前源码；默认不训练。上传已校验合并ZIP，确认GPU和文件落盘后才开RUN_PAIRED；先复现frozen，再四arm各40 updates。不依赖旧scratchpad变量，实际GPU恢复待验证。该文件是收尾冻结快照；源码变更后需同步更新其中的源码包，不能仅重建quickstart就假定它已更新。

源码快照现在也包含 `calibrate.py` 与 `configs/calibration.json`；初始化校准按 [BUILD](../BUILD.md) 调用独立命令。不要将校准结果混入首轮pilot。Launcher已改为实时显示子进程输出，并将日志写入本次RUN_DIR的console.log。当前校准上传副本放本机 `outputs/calibration-20261028.ipynb`，不改变旧的Colab上传文件。

第 3 节新增 `RUN_PILOT=False`。选择 GPU 并设为 True 后，在 Colab 安装 `requirements-pilot.txt` 并执行 seed LoRA + 四个单轮训练对照，不读取 test。第 4 节导出包含 adapter 与中间日志，失败后也可导出。步骤见 [BUILD](../BUILD.md#一轮-gpu-pilot)。A100/LoRA首轮实跑已核验；自动下载组件在本次浏览器失败，结果经文件面板由用户下载后核验。新版launcher另保存console.log。

[quickstart.zh-CN.ipynb](quickstart.zh-CN.ipynb) 内嵌源码 ZIP 与 SHA 清单，打开 private notebook 需本人仓库权限；runtime 不需 GitHub token 或 MCP。

默认运行离线检查与题目生成。`RUN_MODEL_PROBE=False`，不会自动安装模型依赖、下载权重或启动训练。要跑冻结 LM 可行性 probe 时自行选 GPU、将开关改为 True；该入口尚未做实际 Colab GPU 验证。

最后一个 cell 导出结果、源码快照和 manifest 到 ZIP。VM/GPU 额度与 Drive 权限按账号分别管理。源码/配置变动后执行 `python scripts/build_notebook.py` 更新内嵌快照；`--check` 可检查是否同步。
