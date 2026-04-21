# CTU-13 场景与行为标签参考

本文档用于说明当前工程中 `data/mappings/ctu_scenario_mapping.json` 的设计依据，方便后续在论文中撰写“数据集说明”“标签重构设计”与“二级分类标签定义”。

## 1. 设计原则

- 保留 CTU-13 原始的 `Scenario / Family` 信息，作为辅标签
- 将原始场景中的协议、攻击动作归并为系统主标签“攻击行为类型”
- 主标签尽量面向系统展示和答辩表述，而不是完全照搬数据集缩写

## 2. 主标签体系

- `C&C通信`
- `扫描探测`
- `下载/传播`
- `DDoS/拒绝服务`
- `垃圾邮件/异常会话`

## 3. 当前映射摘要

| Scenario | Family  | 活动标签 | 主行为标签 |
| --- | --- | --- | --- |
| 1 | Neris | IRC, SPAM, CF | 垃圾邮件/异常会话 |
| 2 | Neris | IRC, SPAM, CF | 垃圾邮件/异常会话 |
| 3 | Rbot | IRC, PS, US | 扫描探测 |
| 4 | Rbot | IRC, DDoS, US | DDoS/拒绝服务 |
| 5 | Virut | SPAM, PS, HTTP | 下载/传播 |
| 6 | Menti/Donbot | PS, HTTP | 扫描探测 |
| 7 | Sogou | HTTP | C&C通信 |
| 8 | Murlo | PS | 扫描探测 |
| 9 | Neris | IRC, SPAM, CF, PS | 垃圾邮件/异常会话 |
| 10 | Rbot | IRC, DDoS, US | DDoS/拒绝服务 |
| 11 | Rbot | IRC, DDoS, US | DDoS/拒绝服务 |
| 12 | NSIS.ay | P2P | C&C通信 |
| 13 | Virut | SPAM, PS, HTTP | 下载/传播 |

## 4. 使用说明

- 当输入文件包含 `Scenario` 或 `Family` 字段时，系统优先使用该映射表生成行为标签
- 当输入文件缺少场景信息时，系统退回到二级行为分类模型
- 当二级模型不可用时，再退回到基于流特征规则的兜底逻辑

## 5. 后续建议

- 若后续整理到更细的 CTU-13 场景原始标签，应使用真实标签重新训练二级行为分类模型
- 若论文需要更严谨，可将“下载/传播”和“垃圾邮件”进一步拆开为更细粒度的主标签
- 如果老师更强调可解释性，可以在映射表中增加“映射理由”字段并前端展示

## 6. 参考来源

- Stratosphere Laboratory, CTU-13 dataset overview: https://www.stratosphereips.org/datasets-ctu13/
- Botnet dataset with simultaneous attack activity, CTU-13 family/activity summary: https://pmc.ncbi.nlm.nih.gov/articles/PMC9679537/
- Real-time botnet detection on large network bandwidths using machine learning, CTU-13 family naming notes: https://pmc.ncbi.nlm.nih.gov/articles/PMC10017669/
