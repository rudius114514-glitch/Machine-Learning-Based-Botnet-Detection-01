# 基于机器学习的僵尸网络检测系统设计说明

## 1. 系统定位

本系统定位为“基于机器学习的僵尸网络检测与恶意行为细分分析系统”。  
相较于原有的 Streamlit 原型，系统不再只完成上传文件后的单次检测，而是扩展为包含前后端分离架构、模型切换、特征方案切换、行为细分分析、风险分级和结果管理的完整 Web 系统。

## 2. 总体架构

- 前端：Vue 3 + Element Plus
- 后端：FastAPI
- 算法层：Pandas、scikit-learn、XGBoost、LightGBM
- 数据层：CTU 流量特征文件、模型文件、标签映射表

系统采用两阶段检测框架：

1. 一级检测：对流量执行 Botnet 二分类，输出 Normal 或 Botnet
2. 二级分析：对已判定为恶意的流量进行攻击行为类型分析，并补充家族/场景标签

## 3. 功能模块

- 首页总览：展示系统定位、流程与模块概览
- 流量检测：上传文件、切换模型、设置阈值、启动检测
- 模型对比：展示不同机器学习模型在实验中的性能指标
- 特征分析：展示 Top20 关键特征和 57 维基线方案
- 攻击画像分析：展示行为类型、家族标签、风险等级和异常源 IP
- 结果管理：查看记录、筛选结果、导出检测结果

## 4. 数据流

1. 用户上传流量文件
2. 后端解析 CSV/TXT 并进行字段标准化
3. 按模型约束执行 Top20 或 57 维特征对齐
4. 一级模型输出攻击概率
5. 攻击判定阈值直接决定是否归为 Botnet
6. 对恶意流量补充行为类型、家族标签和风险等级
7. 前端展示总览、结果表格、异常源 IP TopN 和标签统计

## 5. 关键设计决策

### 5.1 特征方案

- 保留 57 维基线特征，用于论文实验对照
- 默认使用 Top20 关键特征，降低冗余维度，提高推理效率与可解释性

### 5.2 模型策略

- 系统支持多模型切换
- 当前已在系统骨架中纳入 Logistic Regression 和 Random Forest 的模型位
- XGBoost、LightGBM 保留接口与模型注册信息，待依赖和模型文件准备完毕后启用

### 5.3 攻击分析标签体系

- 主标签：攻击行为类型
  - C&C通信
  - 扫描探测
  - 下载/传播
  - DDoS/拒绝服务
  - 垃圾邮件/异常会话
- 辅标签：家族/场景标签
  - Neris
  - Rbot
  - Virut
  - 其他 CTU 场景标记

当前工程已增加一个二级行为分类模型：

- 模型名称：`botnet_behavior_rf_top20.pkl`
- 训练方式：基于 Top20 特征和规则生成的伪标签进行训练
- 当前定位：工程化过渡版本，用于替代纯规则推理
- 后续升级方向：使用真实 CTU-13 场景标签映射后的行为主标签重新训练

同时，系统已经支持 CTU-13 的场景/家族映射识别：

- 映射文件：`data/mappings/ctu_scenario_mapping.json`
- 识别字段：`Scenario`、`scenario_id`、`Family`、`attack_type` 等
- 当前优先级：场景映射 > 家族映射 > 攻击关键词映射 > 二级模型推理 > 规则兜底

### 5.4 阈值机制

- 攻击判定阈值：直接决定样本是否为恶意流量
- 高危阈值：在恶意流量中划分中风险和高风险

## 6. 当前工程实现

### 后端

- `backend/app/main.py`：FastAPI 应用入口
- `backend/app/api/routes.py`：健康检查、模型查询、特征查询、文件预览、完整检测、结果查询接口
- `backend/app/services/feature_service.py`：流量文件解析与特征对齐
- `backend/app/services/model_service.py`：模型注册、模型加载、一级检测流程
- `backend/app/services/analysis_service.py`：行为细分分析、风险等级、源 IP 提取
- `backend/app/services/result_store.py`：历史任务缓存与结果管理

### 前端

- `frontend/src/router/index.ts`：路由规划
- `frontend/src/components/AppShell.vue`：整体后台布局
- `frontend/src/views/*.vue`：六大页面模块
- `frontend/src/stores/detectionStore.ts`：最近检测结果与历史任务共享状态

## 7. 下一步工作

1. 补齐 XGBoost 和 LightGBM 的可部署模型文件
2. 用真实 CTU 场景标签替换二级分析中的伪标签训练逻辑
3. 将首页、结果管理、攻击画像中的统计图进一步升级为 ECharts 图表
4. 将内存历史任务缓存升级为数据库持久化
5. 在论文中补充系统设计图、模块图、接口说明和实验分析

## 8. 当前已打通的接口

- `GET /api/health`：服务健康检查
- `GET /api/models`：获取模型注册信息与可用状态
- `GET /api/features`：获取特征方案列表
- `GET /api/samples`：获取内置样例列表
- `POST /api/detect/full`：上传文件并执行完整检测
- `POST /api/detect/sample`：对内置样例执行完整检测
- `GET /api/results`：获取历史任务列表
- `GET /api/results/{task_id}`：获取指定任务结果
- `GET /api/export/{task_id}`：导出指定任务 CSV 结果
