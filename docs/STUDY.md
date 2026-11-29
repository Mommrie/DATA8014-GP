# 课程项目实验框架

[27/27 完整结果、协议锁和联合校验](../artifacts/final-study/README.md)。

[Colab入口](../notebooks/study.zh-CN.ipynb) · [研究矩阵](../configs/study.json) · [训练参数](../configs/multiround.json) · [Proposal](../proposal/proposal.pdf)

## 框架解决什么问题

课程4.6c要求区分正确性筛选的选择效应与继续训练的影响，并研究任务频率/难度、弱任务和数据保留。本框架固定生成机会，先记录proposal→accepted，再记录sampled sequences→loss tokens，最后比较固定题库的能力曲线；不把这些阶段当成同一个指标。

```mermaid
flowchart TD
 A[源码与配置检查] --> B[冻结协议和题库指纹]
 B --> C[每seed初始SFT / 验证缓存]
 C --> D[各arm四轮自身生成与训练]
 D --> E[独立核验采样、曝光、权重链]
 E --> F[评估全部保存轮次的test]
 F --> G[任务台账与失败记录]
 G --> H[CSV、配对差、缺失项与曲线]
 H --> I[归档校验和报告写作]
```

## 预先固定的研究矩阵

| 层级 | 设置 | Jobs | 解释范围 |
|---|---|---:|---|
| Core | seeds15/16/17 × uniform、4:2:1:1 × current；四训练arm+frozen | 6 | 同任务设定下的频率与训练对照 |
| Rotation | 三seed × skew的另外三个循环旋转 × current；四arm | 9 | 将频率效应与特定任务身份区分 |
| Retention | 三seed × uniform/主skew × cumulative/replay；pooled、balanced | 12 | 历史积累与初始真值replay的机制对照 |

全部job四轮、每轮512候选、40updates、有效batch8、LR5e-5、greedy k1；模型和初始SFT沿用已核验设置。Retention只追加两个关键筛选arm，避免无必要地重复Oracle/unfiltered。Core的current提供其比较基线。

**27项是计划，不是已完成数量。** `suite.json`和自动报告给出每项状态。Core全部完成不意味着rotation/retention完成；在rotation不足时，频率结论限于具体任务配置。无显著性保证，允许原假设不成立。

## 协议锁与test边界

`protocol-lock.json`记录代码/配置、初始监督来源、完整题库指纹、27项矩阵、评价轮次、deployment weights和主要比较。修改源码/配置/题库会使同一锁下的运行或test入口拒绝执行。锁提供工程追溯，不能替代外部预注册或研究者不根据结果修改计划的纪律。

每个job先完成所有训练和selection日志，再核验并解码test。初始及每个成功更新轮次都评估；不选best round。已经看过test后，不继续用它调参。若必须修协议，另标修订、说明哪些test已看过；不能重新宣称该test从未使用。

`run.json`的`test_viewed=false`专指训练阶段未使用test；suite/evaluation/events单独记录后来实际发生的test访问。汇报当前研究的test状态应看suite，不能只摘取训练文件。

固定deployment weights为R/S/A/C=4:2:1:1，所有训练条件下保持一致。Rare accuracy为候选频率最小的两个任务平均分；uniform时不定义rare，不事后把最低分任务叫rare。JSON保留task×difficulty的全部准确率；CSV另提供逐任务结果、曝光及成本。

## 运行和恢复

Colab中上传已核验的10-30合并ZIP，按notebook恢复初始监督与原adapter。默认不启动GPU训练。可运行：

```bash
python code/study.py prepare --calibration <calibration-source> --output <新的study目录>
python code/study.py run --study <study目录> --calibration <calibration-source> --lock-sha <准备时打印的SHA> --jobs s16-q4211-current
python code/study_report.py --study <study目录> --output <新的analysis目录> --plots
```

不带`--jobs`表示执行完整已锁定矩阵，运行前检查预算。只从锁内选择jobs不改变协议；调超参或加未计划条件必须另开研究记录。恢复使用相同命令；已完成任务会重验并跳过。训练已验但test未完成时不重新训练。失败attempt原样保留，重试使用新目录。执行器有lease防止同目录同时开两个runner；不要用另一个浏览器重复点运行。

独立seed16/17从同一1,024道监督题重新SFT；首次完成后缓存initial，其他频率/retention条件只在签名和权重SHA完全匹配时复用。签名包括seed、初始学习率、480步、监督ID及相关模型设置。不会把Oracle更新后的adapter作为初始模型。

## 故障与不完整结果

- 空池或balanced缺task支持：终止该arm，保留候选和缺失task；后续轮次缺失，不按0准确率填充。
- 生成格式错误、空回答、超长情况保留在候选；严格最终答案检查，不执行模型文本为代码。
- 中断、异常和失败attempt写入events/台账；恢复不删除旧日志。若runtime完全丢失，先恢复完整study归档和initial缓存，再用相同锁继续。
- 并非每个故障都有可恢复的optimizer：本协议每轮重置optimizer；中断轮次可以在新的attempt中从相同initial重跑，不能把半轮训练当作已完成轮次。

## 自动结果和解释

`per-seed-round.csv`含每seed每轮宏平均、最弱、rare、固定weighted准确率及相对初始差；接受数、样本/token曝光、重复率、耗时/显存和候选生成成本。第一轮共同生成池的成本标记shared，不应按arm重复相加；summary按实际cost文件只计一次物理生成。

`summary.json`含27项coverage、所有轮次的均值/sample SD、同seed配对差和缺失seed列表。`REPORT.md`直接标明core是否完成。n<3时属于未完整覆盖；n=1不填SD。任务、题目和多个轮次不能当成新增独立训练seed。图展示固定round曲线，不做挑选checkpoint。

主要比较为pooled−unfiltered和balanced−pooled；Oracle为继续训练且增加正确监督的参照。Replay含初始真值，累积包含旧模型输出；来源与年龄日志用于解释，不能把两者都称为无额外监督的改进。

## 归档

保留锁、完整bank、事件、suite、所有attempt、initial缓存、全部round adapters、候选/selection/test预测、源码manifest和报告。Notebook提供完整batch ZIP；较大研究可用`scripts/archive_study.py`分包，避免重下整套权重。下载后先查用户自定义系统Downloads，再验证SHA/manifest并复制到工作区inbox，原件保留。

## 课程交付仍需完成

框架通过工程核验与GPU演示，不等于已完成27项实验或final report。还需运行足够的core/rotation及必要retention，形成支持清晰结论的研究；完成11-04短展示和12-04报告/展示、成员实际贡献、AI使用与组员内容审阅。平台提交须按实际通知，仓库push不是课程提交。
