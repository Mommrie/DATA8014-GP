# DATA8014 Group 15 · 4.6c

**Does correctness filtering amplify task imbalance during self-training?**

研究正确性筛选怎样改变自训练数据的任务构成，以及多轮训练、任务频率/难度和数据保留会怎样影响弱任务。当前是项目搭建阶段，**没有本方向的真实自训练结果**。

## 从哪里开始

- [Proposal、timeline 与 TODO](PROPOSAL.md)：原问题、假设、对照、预算和待办。
- [中文运行指南](BUILD.md)：本地离线检查、候选审计、可选 LM 生成与结果文件。
- [中文 Colab 入口](notebooks/quickstart.zh-CN.ipynb)：内嵌可校验源码，默认只做离线工程检查。
- [相关工作](docs/LITERATURE.md)、[课程要求](docs/COURSE.md)、[队友扩展](docs/EXTENDING.md)。

## 目录

| 目录 | 内容 |
|---|---|
| [code](code/README.md) | 四类符号任务、最终答案检查、筛选审计与冻结 LM 可行性 probe |
| [configs](configs/README.md) | 小规模 probe 配置；不是正式多轮研究配置 |
| [notebooks](notebooks/README.md) | Colab 源码快照、运行与导出 |
| [scripts](scripts/README.md) | 打包、仓库检查与可选微型模型集成检查 |
| [artifacts](artifacts/README.md) | 解析机制示例与工程验证；无真实研究分数 |
| [docs](docs/README.md) | 课程要求、文献与扩展说明 |

## 一起使用

每位组员使用自己的 GitHub 与 Colab 账号；GitHub 权限不共享 GPU 额度或 Drive 文件。较大改动可以开分支讨论，小修改按组内习惯同步即可。运行结果用不同目录保存，重要输出及时导出。

仓库只包含可共享的代码、配置和项目说明；原始课程 PDF、投标文件、成员行政信息、权重和本机备份留在仓库外。最终书面提交仍须按课程要求列出全体成员、真实贡献与工具使用。
