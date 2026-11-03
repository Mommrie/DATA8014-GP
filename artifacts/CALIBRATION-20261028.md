# Seed能力校准：2026-10-28

**2026-10-29更新：完整合并ZIP已下载并完成本地独立核验**。SHA一致；内外层56个结果文件、源码manifest、所有selection/候选audit/曝光统计及三份不同adapter通过检查。原件保留 `_inbox/`，副本及展开在本机 `outputs/calibration-a100-20261028/`。下文“尚待下载”是当时状态，现已完成。

三个真实A100条件已完成，均为seed15、Qwen2.5-0.5B固定revision、LoRA r8/alpha16、q_proj/v_proj、回答序列等权loss。**仅探索初始化；没有新增自训练更新，没有查看test，没有锁定正式多轮协议。**

完整运行元数据已从Colab纯文本输出读回并保存：[JSON](calibration-a100-20261028.json)。[结果截图](calibration-a100-20261028-summary.png)及[运行状态截图](calibration-a100-20261028.png)保留界面证据。**完整原始输出与adapter仍待用户下载后进行本地逐文件复核**，不能将元数据读回称作原始归档本地核验完成。

## 预先设置的比较

1. `more_steps`：保留原256题seed、128候选题和64 selection题，独立从同一base初始化，将seed训练从120增至480 updates。并非原120步运行的逐步续训；有放回抽样生成的整体序列不同。
2. `more_data`：仍480 updates，seed扩展为1024题，包含原256题；新增题排除原题库所有ID，selection和候选题保持原样。
3. 两个原长度条件仍未满足最低通过数后，探索 `short_strings`：1024题、480 updates不变，只将reverse/sort长度改成3–4（easy）、5–7（hard），输入输出仍是连续字符串；生成新字符串seed/selection/候选，排除原题库和扩充库所有ID。Add/count题目分区保持原样。**新长度域的macro不能与旧域直接比较。**

最低可用性门槛在运行前设为：候选池每个任务至少4/32通过。达到门槛只是避免极端小池的初步条件，不等于难度冻结、样本充分或具备跨seed稳定性。

## 实测结果

各条件均评估固定32道训练题诊断，以及64道selection题；训练题诊断不代表泛化。

| 条件 | seed题数 | updates | 训练题诊断macro | selection macro | 候选通过数 reverse/sort/add/count | 每任务≥4 |
|---|---:|---:|---:|---:|---|---|
| 首轮原长度seed（历史） | 256 | 120 | 未测 | 39.0625% | 0 / 1 / 30 / 9 | 否 |
| more_steps（原长度） | 256 | 480 | 90.625% | 34.375% | 1 / 1 / 32 / 11 | 否 |
| more_data（原长度） | 1024 | 480 | 56.25% | 45.3125% | 2 / 4 / 31 / 18 | 否 |
| short_strings（新长度域） | 1024 | 480 | 59.375% | 62.5% | 12 / 14 / 29 / 27 | 是 |

原长度more_steps的训练题与selection差距很大，说明这次运行中单纯增加步数没有解决新题泛化；不能据一个seed判定所有训练设置都会如此。扩大题目覆盖改善了这个selection上的macro，但reverse仍0/16，不宜据此直接推进正式多轮。

短域selection逐任务：reverse3/16（18.75%）、sort7/16（43.75%）、add15/16（93.75%）、count15/16（93.75%）。短域训练诊断sort仅1/8，诊断样本很小，不能用它单独评价整体拟合；继续核查完整输出和按难度分组结果。短域候选通过82/128，无任务零接受。若后续做balanced任务曝光，必须从同一候选池分叉并记录重复率。

## Token与错误诊断

首轮输出中reverse/sort常产生字符顺序或数量错误，而非单纯附带解释或超长截断。例如 `cabfcaa` 的正确排序是 `aaabccf`，模型给出 `aabccff`。

Colab固定tokenizer实测：`bedbdd` → `bed | bdd`，目标 `ddbdeb` → `ddb | deb`；`aacefb` → `a | ace | fb`，目标 `bfecaa` → `bf | ec | aa`。任务需要重组字符，不能只倒序排列token。这说明存在表示层面的难点，**未隔离证明token化是失败原因**；本轮未改变tokenizer或引入空格字符协议。

## 运行与归档状态

- 前两条件总耗时539.34秒，短域条件266.42秒；均标记 `complete`。环境仍是A100-SXM4-40GB、torch2.11.0+cu130、transformers4.57.6、PEFT0.17.1。
- 前两条件源码ZIP SHA：`798f62591d68b2719c53827c145d02fe87560c5f65f4b1f627d2ac3bd1baf479`；短域源码ZIP SHA：`fafe977c03049cb399ebb278d34ffcebc7a81ef045cdd7f93c67ef86e23affa3`。两份源码/配置均保存在各自归档中，没有覆盖首轮。
- 工程检查由18项增至19项，均在本机与Colab通过；新增检查覆盖嵌套监督题集、原域分区不变、短域排除旧ID及train/selection/candidate不重叠。
- Colab已生成 **`DATA8014-calibration-all-A100-20261028.zip`**，7,087,611 bytes。外层含短域完整输出/adapter及嵌套的前两条件原始ZIP，因此三个条件只需下载这个合并包。
- 合并包SHA-256：`b2d5a1a171046ea5d6b6bd5d1223c4f888e4290290e6cd0d92b98bee4fdd1725`。文件面板下载已触发，工具等待下载事件超时；尚未发现其落入本机 `_inbox/`。不重复访问受限的浏览器内部下载页。

## 下一步

先保存完整合并ZIP并本地核验adapter、候选与曝光统计，再以短域checkpoint和固定池验证四个单轮对照都能执行；之后锁定正式多轮的生成频率、独立训练seeds、候选规模、预算与holdout协议。原长度失败结果继续保留，正式报告明确这是符号任务可行性研究，不泛化宣称真实世界任务不平衡已经验证。
