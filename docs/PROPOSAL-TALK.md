# 11-04 proposal短展示提纲

建议约4—5分钟，实际时长以学院安排为准；这是讲稿提纲，不是已排版slide，也不代表已完成组内演练。成员按实际商定分工讲解。

## 1. 问题与意义（约45秒）

“Correct answers are not necessarily representative training data.” 同样给四个任务生成机会，通过检查的答案比例仍可能差很多。我们研究筛选是否改变任务曝光，以及反复训练是否把这种差别变成能力差别。

给出`p_t = q_t a_t / sum(q_j a_j)`，说明这是当轮计数恒等式，不是关于多轮能力的新理论。接受率相同则份额不变，不能先假定一定放大。

## 2. 已有工作和我们做什么（约45秒）

STaR/ReST-EM提供生成—核验—学习背景；DAST已经讨论难题欠采样，并改生成预算及长度。我们的定位是受控诊断：固定生成机会，单独改变task frequency与规则难度，比较实际采样曝光和弱任务表现，不宣称新的平衡算法。

## 3. 实验设计（约90秒）

四个可严格核验的任务：reverse、sort、add、count。各有两档输入复杂度，先测初始能力，不把设计档位直接称为模型难度。

同seed从相同初始checkpoint分叉为frozen、Oracle、unfiltered、pooled correct、balanced correct。Oracle用了真值，信息更强；unfiltered改变了错误率；balanced改变曝光也可能增加重复。第一轮同池audit，后续各arm自己生成。

四轮、三训练seeds、uniform/skew及身份轮换；更新和序列预算相同，token实际另报。比较当前轮、累积历史、25%初始真值replay。讲清初始SFT与候选/selection/test互斥，以及零支持失败不偷偷补真值。

## 4. 当前证据与下一步（约60秒）

Proposal中的512题两轮结果是selection可行性，pooled与balanced同为63.09% macro，但worst task不同；不支持普遍有效性或持续放大。展示时若引用后续锁定study结果，应明确其实际job/seed覆盖，不能把单seed或部分矩阵当作三seed结论。

后续按固定协议报告所有round、macro/worst/预定义rare和实际曝光。即便假设不成立，也可回答“何时份额变化没有造成能力退化”“何时平衡因重复/零支持而失败”。最后展示可重跑入口、原始记录核验和剩余工作。

## 应准备回答

- 为什么不能只比pooled与frozen？继续训练本身会改变模型，需要Oracle/unfiltered等参照。
- 为什么不是完整STaR/DAST复现？任务、生成预算、rationalization和训练目标不同，定位为受控机制研究。
- 为什么balanced不保证更好？低接受率task可能重复过多，曝光均匀不等于有效多样性均匀。
- 你们测了表示吗？当前测的是自训练后的任务能力及数据影响，不把它等同于已经证明隐藏表示结构改变。
- 结论能推广到数学推理吗？当前仅小型LM的短答案符号任务，不直接外推到长推理或大模型。
