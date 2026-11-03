# 扩展题库两轮 A100 可行性验证

2026-11-02；Group 15 / 4.6c。**真实 GPU、seed 15、均匀频率、两轮、current retention；不是正式多 seed 确认实验。Test 未解码或计算指标。**

## 协议和归档

- 原初始 adapter SHA：`3e7b1313ccc7eefc9179537264404cc95d98880de285ccd1cac6aa785cfbc212`，不使用更新后的 Oracle 代替初始模型。
- Qwen2.5-0.5B 的固定 revision、r8/alpha16 LoRA、序列等权 loss 沿用校准；四 arm 每轮 40 AdamW updates、LR5e-5、有效 batch8，optimizer 每轮重置。
- 新题库 5,120 个唯一 prompt：四轮候选容量4,096，selection512，保留test512；全部排除旧bank IDs。每轮实际候选512、每任务128、每难度64；第一轮共用模型回答，第二轮各 arm 由自己上一轮模型回答。
- reverse/sort easy 有限空间各1,512，排除旧题后各1,360，请求640。均匀抽取未使用字符串，**不是旧pilot的长度等概率采样**。不能直接比较新旧selection macro。hard和其他任务仍按原规则随机生成。
- greedy k1，generation batch16、左padding。生成token、训练样本和loss token各记日志；相同updates/样本数不意味着token总数相同。
- 执行耗时229.87秒，不含安装/恢复。新增320 updates；23项检查在v1启动时通过，修订v2后24项标准库检查通过。v1因有限短串长度分配会使后续split偏向长串而主动中止，未形成完整轨迹、不计入本报告；保留原运行目录。
- 系统下载目录已找到两份原始ZIP，复制至工作区inbox并保留外部原件。新包 `DATA8014-multiround-A100-20261102.zip`：17,031,126 bytes，SHA `e3732087c21c98f1bc095538c5cbfe2c498a3eb39d9a31fad9f6113e453fc58a`。
- `outputs/multiround-a100-20261102/`（项目根目录下）已本地校验94个结果文件、源码manifest和8份不同权重；独立重算全部selection、audit、准确采样schedule、曝光及重复率。跨Python版本的TV求和差异约3e-17，数值检查容差1e-12；ID、计数、schedule和SHA仍精确匹配。

## Selection 结果

下表为百分比；每任务128题，macro的最小步长为1/512。数据来自 [独立核验JSON](multiround-a100-20261102.json)。

| Arm / round | Reverse | Sort | Add | Count | Macro | Worst |
|---|---:|---:|---:|---:|---:|---:|
| Frozen | 26.56 | 36.72 | 91.41 | 75.00 | 57.42 | 26.56 |
| Oracle r1 | 35.94 | 50.00 | 90.63 | 75.00 | 62.89 | 35.94 |
| Oracle r2 | 35.94 | 46.09 | 94.53 | 81.25 | 64.45 | 35.94 |
| Unfiltered r1 | 29.69 | 39.84 | 90.63 | 77.34 | 59.38 | 29.69 |
| Unfiltered r2 | 31.25 | 35.94 | 88.28 | 78.13 | 58.40 | 31.25 |
| Pooled r1 | 31.25 | 46.09 | 92.19 | 82.81 | 63.09 | 31.25 |
| Pooled r2 | 33.59 | 46.88 | 93.75 | 78.13 | 63.09 | 33.59 |
| Balanced r1 | 30.47 | 42.19 | 91.41 | 82.03 | 61.52 | 30.47 |
| Balanced r2 | 37.50 | 41.41 | 91.41 | 82.03 | 63.09 | 37.50 |

## 选择与实际曝光分开

任务顺序R/S/A/C。第一轮共同接受数34/53/118/113，总318；接受构成与均匀proposal的task TV为0.2264。Pooled实际训练抽样40/39/112/129，balanced80/80/80/80。均匀曝光仍有不同token长度和重复。

第二轮Pooled接受39/61/122/112，task TV0.2006；实际抽样47/58/124/91。Balanced接受37/53/115/113，task TV0.2170；实际仍80各任务。两个arm已由不同模型生成，第二轮接受池不能称为同池对照。

Pooled唯一训练题r1/r2为201/210，重复率37.19%/34.38%；balanced为193/185，重复率39.69%/42.19%。第一轮样本来源相同；差异来自采样策略，后续模型反馈也参与。

## 能说和不能说什么

两轮后pooled与balanced宏平均相同，balanced reverse更高、sort更低。当前支持“平均分相同仍可能隐藏任务差异”，**不证明balanced普遍有效**。Pooled的接受task TV从0.2264降至0.2006，不支持本条轨迹中组成偏斜持续单调放大；仍需偏斜频率、身份轮换和三训练seeds。

目前没有预先定义的rare任务（本轮频率均匀），不事后把reverse称作rare。尚无retention实跑或正式test曲线。下一步冻结确认协议与test入口，再运行三seed/frequency主线；停止在selection上逐arm调参。
