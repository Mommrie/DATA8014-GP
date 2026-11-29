# 课程要求与可核对产物

依据课程Project Guidelines §2、§4.6c、§5—8；[课程要求摘记](COURSE.md)、[正式proposal](../proposal/proposal.pdf)。

| 要求 | 当前产物/机制 | 完成边界 |
|---|---|---|
| 明确研究问题、重要性、预期发现 | proposal §1/§4；H1当轮选择、H2学习反馈、H3组成/保留 | 不预设“放大”一定成立；不是新平衡算法 |
| 调查相关工作 | proposal §2、[文献核对](LITERATURE.md) | 区分STaR rationalization、ReST-EM base重启、DAST难度预算；不称完整复现 |
| 计划方法 | proposal §3、[锁定流程](STUDY.md) | task×difficulty、频率旋转、四训练arm+frozen、三seed与retention |
| 区分筛选和继续训练 | Oracle/unfiltered/pooled/balanced；首轮同池，后轮自身生成 | Oracle监督更强；unfiltered同时改变质量，解释不夸大 |
| 平均与弱任务 | macro/worst/task、预定义rare、固定deployment weights、各轮曲线 | rare不事后挑；所有round保留，无best-round选择 |
| 控制数据组成和保留 | current/cumulative/replay；实际sample/token、重复和来源年龄 | Replay包含初始真值；样本数等齐不等于token数等齐 |
| 可复现、能处理失败 | 题库/源码/参数锁、initial cache签名、checkpoint链、失败台账、恢复与独立复核 | 未完成job不记成功、缺失不填零；跨硬件不保证逐bit一致 |
| 正确性/数据隔离 | 精确最终答案checker、old/seed/candidate/selection/test ID隔离、有限空间容量 | 不是推理链正确性证明；新字符串不等于完整OOD |
| ICLR2027 proposal ≤3页正文 | 已有正文3页+参考文献1页、全页渲染检查、两位成员列名 | 未代提交；当前稿已同步3/27项锁后验证，旧快照保留 |
| Final ≤9页正文+repo（如适用） | [27/27 项核验结果、CSV/JSON 与曲线](../artifacts/final-study/README.md)；[报告结构](FINAL-REPORT-OUTLINE.md) | 正式报告待写作 |
| 成员贡献与理解 | 两位成员列名、预留真实贡献记录 | 不按Git提交或AI代写推定贡献；需要双方理解和审阅 |
| AI使用说明 | 最终报告须说明代码/检查/检索/写作等实际帮助 | 不编造人工验证或隐瞒AI；当前README仅记录写作计划 |

本轮的验收标准是：固定协议能启动并恢复；独立seed及频率/retention路径经过GPU检查；test在锁定后解码；原始记录能独立重算；未完成矩阵明确可见；能生成写作所需表、图和成本记录。正式研究结论仍以已完成、已核验的矩阵覆盖为限。
