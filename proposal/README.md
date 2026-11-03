# DATA8014 Group 15 / 4.6c 正式 proposal 稿

本PDF已于11-02续轮更新：明确说明协议锁定后完成3/27项四轮test验证，保留原selection表并标明其阶段，不再宣称test始终未解码。仍为正文3页+参考文献1页，全部页面重新核对。旧PDF和原始源包保留在本机outputs；仓库中的[LaTeX源文件](proposal.tex)、[参考文献](references.bib)及官方样式可重新编译。完整覆盖状态见[锁定Study](../docs/STUDY.md)。本机导出的proposal-source-current-20261103.zip不随仓库上传。

[PDF](proposal.pdf) · [LaTeX](proposal.tex) · [参考文献](references.bib)

2026-11-02，按Course Project Guidelines §2/§5准备。ICLR2027官方样式；正文≤3页，参考文献另页。成员按11-03用户要求改为姓在前的He Minggao、Tang Lanrui，并在提交文稿及其源文件中列出用户提供的UID；不推定分工。尚未代为提交；需要两位组员审阅内容。

正文覆盖问题、重要性、相关工作、方法、预期发现；区分旧64题探索与新512题两轮可行性，后者不能称正式三seed结果。旧4.2 proposal保留在历史目录，未改写。

`iclr2027_conference.sty` / `.bst`从已核验本地官方快照复用，SHA分别为`797deef41724e93761426ac0cbcca46279a91cc650dd1f0ce76a4f08d2098ea6` / `2d67552db7ed38ccfccb5957b52f95656e25c249724761d3cf5f7922ad1844c5`；不修改版心/字号。官方来源：https://github.com/ICLR/Master-Template/tree/master/iclr2027 。

初版在Colab使用官方Tectonic0.17.0编译，Linux musl包SHA `8533d07f9ccbd7a65824b9e0459041bca34af1eb33daba48f59215593753a3b7`；命令`tectonic --keep-logs proposal.tex`。编译日志/页面渲染/质量检查存项目outputs，不把中间图作为提交文件。

第5节映射：研究问题和意义→§1；相关工作→§2；计划方法→§3；预期发现、可行性与安排→§4。最终报告将记录真实成员贡献及AI工具使用；本稿未虚构这些已完成。


11-03署名更新：本地使用官方Windows Tectonic0.17.0重新编译，姓名顺序与UID按用户明确提供的信息填写；正文与实验内容保持原样。编译与渲染记录在项目outputs的proposal-author-update-20261103目录；前版PDF已保留。
