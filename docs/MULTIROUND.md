# 扩展题库与多轮框架

**后续完整Study入口**：[STUDY.md](STUDY.md) / [Colab](../notebooks/study.zh-CN.ipynb)现已增加冻结协议、所有轮次test、27项矩阵、initial cache、恢复与统计报告。本文描述底层selection-only训练阶段；全研究test状态看study台账，不能只看训练文件中的`test_viewed=false`。

[源码](../code/multiround.py) · [配置](../configs/multiround.json) · [Colab入口](../notebooks/multiround.zh-CN.ipynb) · [已实跑证据](../artifacts/MULTIROUND-20261102.md)

## 已实现和边界

支持每arm延续自身模型、每轮新prompt、固定候选机会、均匀与循环旋转的4:2:1:1频率、独立seed SFT、当前/累积/25%初始真值replay、显式零支持失败、来源年龄及实际曝光日志。首次共同回答池做同池audit；后续每arm自己生成。

当前入口**只跑selection**；test512题保留，不生成回答。确认实验前仍需增加显式锁定协议及test评估入口，固定deployment weights、所有轮次曲线和分析脚本。不能把现阶段配置称为已完成确认性预注册。

实际已跑seed15、uniform、current、两轮；其他seeds/频率/retention代码存在，尚未在GPU验证。seed16/17会从相同初始监督题重新训练480步、LR3e-4，adapter随机初始化与次序改变；不是只在seed15权重上换采样seed。现有seed15校准权重可恢复。

## 命令（Colab内）

```bash
python code/multiround.py --calibration <恢复的calibration-source目录> --config configs/multiround.json --output <新目录> --seed 15 --rounds 2 --retention current
```

四轮用`--rounds 4`；偏斜例如`--weights 4 2 1 1`；其他候选见配置。每次输出新目录，不覆盖已有结果。当前notebook默认不训练，显式开启后跑上述两轮。更新源码后运行`python scripts/build_multiround_notebook.py`重建内嵌快照；历史notebook不自动升级。

## 数据和预算

5,120个新题：四轮容量每task/difficulty/round128，selection/test每cell64。候选512时uniform取每cell64；最频繁task在skew取每cell128。不同频率实验共享bank和嵌套prompt前缀；seeds固定数据分割，独立模型训练。

easy reverse/sort全部可能字符串仅1,512，排除旧题后各1,360。先枚举排除、检查容量，再均匀打乱未使用字符串供所有split；不做“先用完3字符，再全部4字符”的顺序分配。此处与旧pilot的长度等概率分布不同。其余域有有界尝试次数，失败立即报错。24项测试覆盖容量、分割互斥、跨轮新题、频率、长度支持、累积去重、零支持及replay份额。

每round/arm保存candidates、audit、schedule（含answer/origin/origin_round）、update/exposure、training、adapter、selection和生成cost。均匀任务采样控制样本数，不控制每任务答案token数。训练loss先每序列按答案token平均，再对序列平均；optimizer每轮重置。

累积用prompt/answer去重，保留最早来源。Replay为25%初始真值、75%当前生成池；balanced arm要求生成池仍有所有task支持，不用replay掩盖其零支持。解析失败、错误回答留在unfiltered；pooled/balanced只收程序检查通过的最终答案。

## 独立核验

```bash
python scripts/verify_multiround.py <展开的results/multiround目录> <code目录> <原calibration-source目录>
```

脚本重算selection、audit、所有采样与retention、样本/token计数、重复率及adapter SHA。浮点绝对容差1e-12只用于重算比例；ID、schedule、计数和SHA精确比较。源ZIP及manifest另用`verify_calibration.unpack`通用检查；不凭界面“完成”认定本地归档完成。
