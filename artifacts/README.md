# 证据与示例

- [最终研究结果（27/27）](final-study/README.md)：三 seed 汇总与配对差值、逐轮 CSV、PNG/PDF 图、协议锁及联合校验。下列条目保留对应的历史阶段。

- [锁定Study框架验收与test](STUDY-20261102.md) / [机器摘要](study-a100-20261102.json) / [完整coverage](STUDY-COVERAGE-20261102.md) / [验收截图](study-a100-20261102.png)：三项四轮GPU任务、31项检查、重复运行跳过、本地475结果/35权重/报告重算通过。**Test已在协议锁定后解码；3/27项完成，不是完整三seed研究。**曲线文件`study-q*-20261102.png`对应真实seed ID。

- [扩展题库两轮A100](MULTIROUND-20261102.md) / [独立核验JSON](multiround-a100-20261102.json) / [完成截图](multiround-a100-20261102.png)：seed15、uniform、current，两轮四arm，selection512；完整新包94结果文件与8权重已本地校验，test未解码。10-30的19.2MB包也已在系统Downloads找到并完成本地归档。下方旧段落的“待保存”是历史状态，以上为准。

- [训练强度与共同低LR复跑](STRENGTH-20261030.md) / [指标与独立核验](strength-low-lr-a100-20261030.json) / [截图](strength-low-lr-a100-20261030.png)：Oracle2×2诊断及四arm统一5e-5/40步后续。Oracle65.625%、pooled59.375%、balanced60.9375%；不宣称平衡有效，test未查看。19.2MB合并原始ZIP待本地保存核验。

- [短域同池四对照](PAIRED-20261030.md) / [指标与核验](paired-a100-20261030.json) / [截图](paired-a100-20261030.png)：2026-10-30恢复frozen并完成四个单轮更新；四组macro都低于frozen。远端55结果文件及统计核验通过，完整原始ZIP待本地保存核验；不是多轮结论。

- [mechanism-example.json](mechanism-example.json)：手设候选比例与接受率的解析例子，没有模型或训练。
- `build-validation.json`：本次源码/打包/文档与微型模型通路的工程检查记录；不是研究指标。
- [首轮A100 pilot](PILOT-20261028.md) / [核验指标](pilot-a100-20261028.json)：真实Qwen seed SFT与单轮更新，selection指标及曝光；balanced correct不可满足。
- [初始化校准](CALIBRATION-20261028.md) / [运行元数据](calibration-a100-20261028.json)：更多steps、更多seed题、短字符串三个A100条件；短域通过最低候选数门槛。两张校准截图保留界面证据，完整合并ZIP已于2026-10-29完成本地逐文件核验。

当前已有真实Qwen 4.6c GPU pilot及seed SFT；仍无正式多轮或新OOD结果。原始归档及权重在本机 `outputs/pilot-a100-20261028/`，不提交Git。摘要包含配置、模型revision、环境、原始归档及adapter哈希，39个结果文件已校验并独立重算主要统计。
