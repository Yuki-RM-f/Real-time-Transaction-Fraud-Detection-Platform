# 实时交易欺诈检测平台 PRD

## 1. 文档概述

| 项目 | 内容 |
|---|---|
| 产品名称 | 实时交易欺诈检测平台 |
| 产品定位 | 面向业务演示、贴近真实开发的泛金融实时交易风控平台 |
| 目标用户 | 风控运营、策略经理、模型算法人员、业务管理层 |
| 核心能力 | 实时交易接入、模型评分、风险分层、处置决策、人工审核、规则解释、图关系分析、模型监控 |
| 技术形态 | 前后端分离 Web 平台 |
| 后端建议 | FastAPI + PostgreSQL + Redis + 模型服务 |
| 演示数据 | 实时 API 接入设计 + CSV 回放模拟 |
| 权限要求 | 首版不区分权限，所有功能默认可见 |

本 PRD 基于模型训练文档进行产品化设计。当前模型项目已经完成本地 CSV 输入、IEEE identity 合并、时间顺序切分、异构图构建、图时序特征、HGT/GNN 训练和流式回放 smoke check；当前最佳 HGT/GNN 模型达到 ROC-AUC 0.968548、AP 0.746834、KS 0.825646、F1 0.717888，阈值为 0.935583。

---

## 2. 产品背景与业务目标

### 2.1 背景

在泛金融交易场景中，欺诈交易通常具有以下特征：

- 单笔交易本身可能看不出明显异常；
- 欺诈行为往往通过设备、银行卡、邮箱、地址、账户、收款方等多实体关联体现；
- 交易风险具有明显时序特征，例如短时间高频交易、同设备多账户交易、历史高风险实体复用；
- 单纯依赖规则容易误杀或漏拦，需要引入模型评分；
- 单纯依赖模型又难以解释，需要规则命中、风险标签和图关系辅助业务理解。

当前训练项目采用“异构图 + 图时序特征 + 实时回放”的技术路线，对交易、客户、银行卡、设备、邮箱、地址、identity 等实体进行图建模，并对单笔交易输出欺诈概率、风险等级和处置动作。

### 2.2 产品目标

平台目标是将离线训练得到的实时交易欺诈检测模型，模拟上线到真实业务系统中，形成完整闭环：

1. 接入实时交易数据；
2. 进行字段校验、特征构造和模型评分；
3. 输出风险分、风险等级和处置动作；
4. 对中风险交易进入人工审核；
5. 对高风险交易直接拦截；
6. 展示风险原因、规则命中和图关系路径；
7. 监控模型效果、交易风险趋势和系统运行状态；
8. 支持业务演示、模型效果展示和后续开发落地。

---

## 3. 产品范围

### 3.1 首版包含

| 模块 | 是否包含 | 说明 |
|---|---:|---|
| 管理驾驶舱 | 是 | 展示业务核心指标、风险分布、交易趋势 |
| 实时监控大屏 | 是 | 展示实时交易流、风险告警、地图风险分布 |
| 交易查询 | 是 | 查询历史交易、筛选风险等级和处置结果 |
| 交易详情 | 是 | 展示交易基础信息、模型评分、风险等级、最终处置 |
| 人工审核工作台 | 是 | 处理中风险交易，支持审核状态流转 |
| 策略规则引擎 | 是 | 支持规则配置、规则组、优先级、命中记录、模拟测试 |
| 图关系分析 | 是 | 支持交易 ID 搜索、二度关系展开、风险路径解释 |
| 模型管理 | 是 | 展示当前模型和历史模型对比 |
| 模型监控 | 是 | 展示模型效果、数据质量、评分延迟和业务转化指标 |
| 数据接入管理 | 是 | 支持 API 接入说明和 CSV 回放任务 |
| 权限系统 | 否 | 首版不区分权限 |

### 3.2 首版不包含

| 功能 | 不纳入原因 |
|---|---|
| 复杂权限控制 | 用户明确选择首版不分权限 |
| 高风险人工复核放行 | 高风险拦截为终态，不允许人工释放 |
| 真实支付网关对接 | 当前为演示平台，采用 API mock 和 CSV 回放 |
| 真实图数据库落库 | 首版可用 PostgreSQL 存储图节点边关系，后续可扩展 Neo4j |
| 在线模型自动重训 | 当前只做模型版本展示与监控，不做自动训练编排 |

---

## 4. 核心业务流程

### 4.1 实时评分流程

```text
交易请求进入
   ↓
字段校验与标准化
   ↓
实时特征构造
   ↓
调用模型服务
   ↓
输出 fraud_score
   ↓
风险等级划分
   ↓
规则命中解释
   ↓
生成最终处置动作
   ↓
写入交易、评分、规则命中、审核任务
   ↓
前端实时展示
```

### 4.2 默认风险分层逻辑

平台支持后台配置阈值，但首版默认采用以下策略：

| 风险等级 | 分数区间 | 处置动作 | 说明 |
|---|---:|---|---|
| 低风险 | `score < 0.5` | `allow` 放行 | 正常通过 |
| 中风险 | `0.5 ≤ score < 0.935583` | `review` 人工审核 | 进入审核工作台 |
| 高风险 | `score ≥ 0.935583` | `block` 拦截 | 拦截为终态，不允许人工放行 |

说明：`0.935583` 来自当前最佳 HGT/GNN 模型的验证集 F1 最优阈值。当前文档也指出，生产阻断阈值后续仍需结合误杀成本、拒付金额、审核容量和业务收益函数重新校准。

### 4.3 规则与模型融合逻辑

用户选择：**模型优先，规则只作为解释**。

因此首版决策逻辑如下：

```text
最终风险等级 = 由模型 fraud_score 决定
最终处置动作 = 由风险等级决定
规则命中结果 = 用于解释、展示、筛选、告警和模拟测试
```

即使命中黑名单类规则，首版也不直接覆盖模型决策。规则命中会作为：

- 风险原因标签；
- 交易详情解释；
- 审核辅助信息；
- 图关系分析入口；
- 规则模拟测试结果；
- 后续版本策略融合依据。

---

## 5. 页面结构与路由设计

### 5.1 菜单结构

| 一级菜单 | 二级页面 | 路由 | 说明 |
|---|---|---|---|
| 风控概览 | 管理驾驶舱 | `/dashboard` | 业务指标总览 |
| 风控概览 | 实时监控大屏 | `/realtime-monitor` | 实时交易流与地图风险 |
| 交易中心 | 交易列表 | `/transactions` | 交易查询与筛选 |
| 交易中心 | 交易详情 | `/transactions/:id` | 单笔交易详情 |
| 审核中心 | 人工审核工作台 | `/reviews` | 中风险交易审核 |
| 规则中心 | 规则列表 | `/rules` | 规则管理 |
| 规则中心 | 规则模拟测试 | `/rules/simulator` | 输入交易样本测试规则命中 |
| 图分析 | 图关系分析 | `/graph-analysis` | 实体关系和风险路径 |
| 模型中心 | 模型管理 | `/models` | 当前模型与历史模型对比 |
| 模型中心 | 模型监控 | `/model-monitoring` | 模型效果、数据质量、延迟 |
| 数据中心 | 数据接入管理 | `/data-ingestion` | API 接入和 CSV 回放 |

---

## 6. 页面详细需求

### 6.1 管理驾驶舱 `/dashboard`

#### 页面目标

面向业务管理层和风控负责人，展示今日整体风控效果。

#### 核心指标卡

首页优先展示业务指标，模型指标放到模型监控页。

| 指标 | 口径 |
|---|---|
| 今日交易量 | 当日进入平台的交易总笔数 |
| 今日交易金额 | 当日交易金额总和 |
| 风险交易数 | 中风险 + 高风险交易数量 |
| 拦截交易数 | 高风险且处置为 `block` 的交易数量 |
| 人工审核数 | 中风险且进入审核工作台的交易数量 |
| 预估挽损金额 | 被拦截交易金额 × 预估欺诈确认率 |

#### 图表区域

| 图表 | 说明 |
|---|---|
| 交易量趋势 | 按分钟/小时展示交易量 |
| 风险等级分布 | 低/中/高风险占比 |
| 处置动作分布 | allow/review/block 占比 |
| 风险金额趋势 | 高风险交易金额走势 |
| 地区风险分布 | 根据模拟地区展示交易量和高风险占比 |
| Top 风险原因 | 展示规则命中标签和模型解释标签排行 |

#### 前端组件建议

- `MetricCardGroup`
- `TransactionTrendChart`
- `RiskLevelPieChart`
- `ActionDistributionChart`
- `RegionRiskMap`
- `TopRiskReasonList`

---

### 6.2 实时监控大屏 `/realtime-monitor`

#### 页面目标

面向业务演示，展示实时交易进入、实时评分、实时拦截、风险告警。

#### 页面布局

| 区域 | 内容 |
|---|---|
| 顶部指标栏 | 今日交易量、风险交易数、拦截交易数、预估挽损金额、平均评分延迟 |
| 左侧地图 | 地区交易量、高风险占比、风险金额 |
| 中部实时交易流 | 最新交易按时间滚动展示 |
| 右侧风险告警 | 高风险交易、规则命中、图关系异常 |
| 底部趋势图 | 最近 30 分钟交易量与风险交易趋势 |

#### 实时交易流字段

| 字段 | 说明 |
|---|---|
| transaction_id | 交易 ID |
| event_time | 交易时间 |
| amount | 交易金额 |
| source_id | 用户 / 付款方 |
| dest_id | 商户 / 收款方 |
| card_id | 银行卡标识 |
| device_id | 设备标识 |
| email_domain | 邮箱域名 |
| address | 地址或地区映射 |
| transaction_type | 交易类型 |
| fraud_score | 模型风险分 |
| risk_level | 风险等级 |
| action | 处置动作 |
| hit_rules | 命中规则 |
| model_version | 模型版本 |
| explanation_tags | 风险解释标签 |

---

### 6.3 交易列表 `/transactions`

#### 页面目标

提供全量交易查询、筛选、导出和详情跳转能力。

#### 筛选条件

| 条件 | 类型 |
|---|---|
| 交易 ID | 精确搜索 |
| 用户 ID | 精确搜索 |
| 设备 ID | 精确搜索 |
| 银行卡 ID | 精确搜索 |
| 邮箱域名 | 下拉/模糊搜索 |
| 风险等级 | 低/中/高 |
| 处置动作 | allow/review/block |
| 审核状态 | 未进入审核/待审核/审核中/已通过/已拒绝/已升级 |
| 模型版本 | 下拉选择 |
| 分数区间 | 数值范围 |
| 交易金额区间 | 数值范围 |
| 时间范围 | 日期时间选择器 |

#### 列表字段

| 字段 | 说明 |
|---|---|
| transaction_id | 交易 ID |
| event_time | 交易时间 |
| source_id | 用户 ID |
| dest_id | 商户/收款方 |
| amount | 金额 |
| transaction_type | 类型 |
| fraud_score | 模型分 |
| risk_level | 风险等级 |
| action | 处置动作 |
| hit_rule_count | 命中规则数 |
| model_version | 模型版本 |
| review_status | 审核状态 |
| created_at | 入库时间 |

---

### 6.4 交易详情 `/transactions/:id`

#### 页面目标

展示单笔交易的基础信息、评分结果和最终处置。

#### 页面模块

| 模块 | 内容 |
|---|---|
| 交易基础信息 | 交易 ID、时间、金额、付款方、收款方、交易类型 |
| 实体信息 | card_id、device_id、email_domain、address |
| 模型评分 | fraud_score、risk_level、action、model_version |
| 规则命中 | 命中规则名称、规则类型、命中原因 |
| 风险解释 | 原因标签、Top 风险因子、图关系摘要 |
| 处置结果 | allow/review/block |
| 审核信息 | 若进入审核，展示审核状态和结论 |
| 图分析入口 | 跳转到图关系分析页面并带入 transaction_id |

#### 风险解释示例

| 类型 | 示例 |
|---|---|
| 原因标签 | 设备异常、金额异常、邮箱风险、短时高频、图关系异常 |
| Top 风险因子 | amount、device_history_count_1h、entity_fraud_rate_30d |
| 图关系解释 | 同设备关联多个账户，其中存在历史高风险交易 |
| 规则命中 | 1 小时内同设备多笔交易、同设备关联多个高风险账户 |

---

### 6.5 人工审核工作台 `/reviews`

#### 页面目标

处理中风险交易。高风险交易直接拦截且不允许人工复核放行。

#### 审核对象

仅 `action = review` 的中风险交易进入审核队列。

#### 审核状态流转

```text
待审核 → 审核中 → 已通过
              ↘ 已拒绝
              ↘ 已升级
```

#### 状态说明

| 状态 | 说明 |
|---|---|
| 待审核 | 系统自动分配或待领取 |
| 审核中 | 审核员正在处理 |
| 已通过 | 审核结论为通过，交易放行 |
| 已拒绝 | 审核结论为拒绝，确认风险并拒绝交易 |
| 已升级 | 当前审核员无法判断，升级到高级审核队列；首版仅展示状态，不区分权限 |

#### 审核结论

| 结论 | 业务动作 |
|---|---|
| 通过 | 放行交易 |
| 拒绝 | 确认欺诈并维持拒绝/拦截 |

#### 审核列表字段

| 字段 | 说明 |
|---|---|
| review_id | 审核任务 ID |
| transaction_id | 交易 ID |
| amount | 金额 |
| fraud_score | 风险分 |
| risk_level | 风险等级 |
| explanation_tags | 风险标签 |
| review_status | 审核状态 |
| assigned_to | 审核人，首版可为空 |
| created_at | 创建时间 |
| updated_at | 更新时间 |

---

### 6.6 规则列表 `/rules`

#### 页面目标

提供完整规则引擎管理能力，但首版规则只作为解释，不直接覆盖模型决策。

#### 规则类型

| 规则类型 | 示例 |
|---|---|
| 金额阈值规则 | 单笔交易金额超过设定阈值 |
| 设备黑名单 | device_id 命中黑名单 |
| 邮箱域名黑名单 | email_domain 命中高风险域名 |
| 用户黑名单 | source_id 命中黑名单 |
| 银行卡黑名单 | card_id 命中黑名单 |
| 地址黑名单 | address 命中黑名单 |
| identity 黑名单 | identity 标识命中黑名单 |
| 频次规则 | 1 小时内同设备多笔交易 |
| 图关系规则 | 同设备关联多个高风险账户 |

#### 规则字段

| 字段 | 说明 |
|---|---|
| rule_id | 规则 ID |
| rule_name | 规则名称 |
| rule_group | 规则组 |
| rule_type | 规则类型 |
| priority | 优先级 |
| condition_json | 规则条件 |
| risk_tag | 风险标签 |
| severity | 风险严重度 |
| enabled | 是否启用 |
| created_at | 创建时间 |
| updated_at | 更新时间 |

#### 规则配置示例

```json
{
  "rule_name": "同设备1小时内多笔交易",
  "rule_group": "频次规则",
  "rule_type": "frequency",
  "priority": 80,
  "condition_json": {
    "entity": "device_id",
    "window": "1h",
    "metric": "transaction_count",
    "operator": ">=",
    "threshold": 5
  },
  "risk_tag": "短时高频交易",
  "severity": "medium",
  "enabled": true
}
```

---

### 6.7 规则模拟测试 `/rules/simulator`

#### 页面目标

输入一笔交易样本，模拟该交易会命中哪些规则，并展示模型评分、规则命中和最终处置。

#### 输入方式

1. 手动填写交易字段；
2. 输入交易 ID 从历史交易中加载；
3. 上传 JSON 样本。

#### 输出内容

| 输出 | 说明 |
|---|---|
| 模型风险分 | fraud_score |
| 风险等级 | low/medium/high |
| 处置动作 | allow/review/block |
| 命中规则 | 规则名称、规则组、严重度 |
| 风险标签 | 汇总后的 explanation_tags |
| 决策说明 | 当前首版为模型优先，规则仅解释 |

---

### 6.8 图关系分析 `/graph-analysis`

#### 页面目标

展示交易与用户、卡、设备、邮箱、地址、identity 等实体之间的关联关系，并支持风险路径解释。

#### 首版能力

| 能力 | 说明 |
|---|---|
| 搜索交易 ID | 输入 transaction_id 定位交易节点 |
| 展示一度关系 | 用户、收款方、卡、设备、邮箱、地址 |
| 展开二度关系 | 同设备其他账户、同卡其他交易、同邮箱其他交易 |
| 节点风险染色 | 低风险、中风险、高风险用不同颜色展示 |
| 边类型展示 | 使用、支付、关联、共现、历史风险 |
| 风险路径解释 | 展示“同设备 → 多账户 → 历史欺诈交易”等路径 |

#### 图节点类型

| 节点类型 | 说明 |
|---|---|
| transaction | 交易 |
| source | 付款方/用户 |
| destination | 收款方/商户 |
| card | 银行卡 |
| device | 设备 |
| email_domain | 邮箱域名 |
| address | 地址/地区 |
| identity | 身份标识 |

模型文档中当前 HGT/GNN 图结构包含 11 类节点和 46 类边，交易节点特征为 652 个；首版产品前端不需要展示全部特征，只抽象展示业务可理解的核心实体关系。

---

### 6.9 模型管理 `/models`

#### 页面目标

展示当前线上模型和历史模型对比，突出 HGT/GNN 模型相较旧图时序基线的提升。

#### 模型列表字段

| 字段 | 说明 |
|---|---|
| model_id | 模型 ID |
| model_name | 模型名称 |
| model_type | Logistic Regression / HGT-GNN |
| model_version | 模型版本 |
| artifact_path | 模型产物路径 |
| train_dataset | 训练数据 |
| train_time | 训练时间 |
| threshold | 当前阈值 |
| status | 当前线上/历史归档 |
| description | 模型说明 |

#### 模型对比指标

| 模型 | ROC-AUC | AP | KS | F1 | Top 10% 审核召回 |
|---|---:|---:|---:|---:|---:|
| 旧图时序基线 | 0.868819 | 0.418465 | 0.582881 | 0.415282 | 0.615650 |
| HGT/CUDA 早期全量 | 0.836389 | 0.142785 | 0.556955 | 0.256893 | 0.442175 |
| HGT/CUDA 当前最佳 | 0.968548 | 0.746834 | 0.825646 | 0.717888 | 0.894193 |

当前最佳模型目录为 `artifacts/ieee-cis-full-20260502-hgt-cuda-cache-optimized-v2`，旧图时序基线目录为 `artifacts/ieee-cis-full-20260428-graph-temporal-baseline`。

---

### 6.10 模型监控 `/model-monitoring`

#### 页面目标

监控模型效果、输入数据质量、评分链路性能和业务处置结果。

#### 指标范围

| 类别 | 指标 |
|---|---|
| 模型效果 | AUC、AP、KS、Precision、Recall、F1、Top 10% 审核召回 |
| 数据质量 | PSI、特征缺失率、输入数据量、字段异常率 |
| 系统性能 | 平均评分延迟、P95 延迟、P99 延迟、模型服务成功率 |
| 业务转化 | 低风险通过率、中风险审核率、高风险拦截率、人工审核通过率、人工审核拒绝率 |

#### 展示方式

| 图表 | 说明 |
|---|---|
| 分数分布图 | 展示 fraud_score 分布 |
| 风险等级趋势 | 低/中/高风险占比变化 |
| 特征缺失率趋势 | 监控输入字段质量 |
| PSI 趋势 | 监控特征漂移 |
| 延迟趋势 | 监控模型服务耗时 |
| 审核转化漏斗 | 中风险 → 审核 → 通过/拒绝 |

---

### 6.11 数据接入管理 `/data-ingestion`

#### 页面目标

展示实时 API 接入方式和 CSV 回放演示任务。

#### 接入方式

| 方式 | 说明 |
|---|---|
| 实时 API | 外部交易系统通过 HTTP API 提交交易 |
| CSV 回放 | 使用历史 CSV 数据按时间顺序模拟实时流入 |

#### CSV 回放参数

| 参数 | 说明 |
|---|---|
| file_path | CSV 文件路径 |
| replay_speed | 回放倍速 |
| limit | 最大回放条数 |
| model_version | 使用的模型版本 |
| start_time | 回放起点 |
| status | 未开始/运行中/已完成/失败 |

当前模型项目已经具备 `ReplayStreamScorer` 在线回放 smoke check，但尚未服务化；本 PRD 将其包装为平台中的 CSV 回放任务和实时评分演示能力。

---

## 7. 核心数据字段设计

### 7.1 交易输入字段

用户选择字段贴合当前模型训练基础字段。

| 字段 | 类型 | 必填 | 说明 |
|---|---|---:|---|
| transaction_id | string | 是 | 交易唯一 ID |
| event_time | datetime | 是 | 交易发生时间 |
| source_id | string | 是 | 付款方/用户 ID |
| dest_id | string | 是 | 收款方/商户 ID |
| card_id | string | 否 | 银行卡标识 |
| device_id | string | 否 | 设备标识 |
| email_domain | string | 否 | 邮箱域名 |
| amount | decimal | 是 | 交易金额 |
| transaction_type | string | 是 | 交易类型 |
| label | int | 否 | 离线评估时使用，线上交易可为空 |

基础字段与模型文档中的统一字段保持一致：`transaction_id,event_time,source_id,dest_id,card_id,device_id,email_domain,amount,transaction_type,label`。

### 7.2 评分输出字段

| 字段 | 类型 | 说明 |
|---|---|---|
| score_id | string | 评分记录 ID |
| transaction_id | string | 交易 ID |
| fraud_score | float | 欺诈概率 |
| risk_level | string | low/medium/high |
| action | string | allow/review/block |
| model_version | string | 模型版本 |
| threshold_config_id | string | 阈值配置 ID |
| explanation_tags | array | 风险原因标签 |
| score_latency_ms | int | 评分耗时 |
| scored_at | datetime | 评分时间 |

---

## 8. 数据库设计

### 8.1 表关系概览

```text
transactions
   ├── transaction_scores
   ├── review_tasks
   ├── rule_hit_records
   └── graph_relations

models
   └── model_metrics

rules
   └── rule_hit_records

replay_tasks
   └── transactions
```

### 8.2 `transactions` 交易表

| 字段 | 类型 | 主键/索引 | 说明 |
|---|---|---|---|
| id | bigserial | PK | 自增主键 |
| transaction_id | varchar(64) | UK | 交易 ID |
| event_time | timestamp | IDX | 交易时间 |
| source_id | varchar(128) | IDX | 用户 ID |
| dest_id | varchar(128) | IDX | 收款方 ID |
| card_id | varchar(128) | IDX | 卡 ID |
| device_id | varchar(128) | IDX | 设备 ID |
| email_domain | varchar(128) | IDX | 邮箱域名 |
| amount | numeric(18,2) | IDX | 金额 |
| transaction_type | varchar(64) | IDX | 交易类型 |
| region_code | varchar(64) | IDX | 模拟地区 |
| raw_payload | jsonb | - | 原始请求 |
| created_at | timestamp | IDX | 入库时间 |

### 8.3 `transaction_scores` 评分表

| 字段 | 类型 | 主键/索引 | 说明 |
|---|---|---|---|
| id | bigserial | PK | 自增主键 |
| score_id | varchar(64) | UK | 评分 ID |
| transaction_id | varchar(64) | IDX | 交易 ID |
| fraud_score | numeric(10,6) | IDX | 模型分 |
| risk_level | varchar(32) | IDX | 风险等级 |
| action | varchar(32) | IDX | 处置动作 |
| model_version | varchar(64) | IDX | 模型版本 |
| low_threshold | numeric(10,6) | - | 低/中风险阈值 |
| high_threshold | numeric(10,6) | - | 中/高风险阈值 |
| explanation_tags | jsonb | - | 解释标签 |
| top_features | jsonb | - | Top 风险因子 |
| score_latency_ms | int | IDX | 评分延迟 |
| scored_at | timestamp | IDX | 评分时间 |

### 8.4 `review_tasks` 审核表

| 字段 | 类型 | 主键/索引 | 说明 |
|---|---|---|---|
| id | bigserial | PK | 自增主键 |
| review_id | varchar(64) | UK | 审核任务 ID |
| transaction_id | varchar(64) | IDX | 交易 ID |
| review_status | varchar(32) | IDX | 待审核/审核中/已通过/已拒绝/已升级 |
| review_result | varchar(32) | IDX | pass/reject |
| reviewer | varchar(64) | - | 审核人，首版不做权限 |
| review_comment | text | - | 审核备注 |
| created_at | timestamp | IDX | 创建时间 |
| updated_at | timestamp | IDX | 更新时间 |
| completed_at | timestamp | IDX | 完成时间 |

### 8.5 `rules` 规则表

| 字段 | 类型 | 主键/索引 | 说明 |
|---|---|---|---|
| id | bigserial | PK | 自增主键 |
| rule_id | varchar(64) | UK | 规则 ID |
| rule_name | varchar(128) | IDX | 规则名称 |
| rule_group | varchar(64) | IDX | 规则组 |
| rule_type | varchar(64) | IDX | 规则类型 |
| priority | int | IDX | 优先级 |
| condition_json | jsonb | - | 规则条件 |
| risk_tag | varchar(128) | IDX | 风险标签 |
| severity | varchar(32) | IDX | 严重度 |
| enabled | boolean | IDX | 是否启用 |
| created_at | timestamp | IDX | 创建时间 |
| updated_at | timestamp | IDX | 更新时间 |

### 8.6 `rule_hit_records` 规则命中表

| 字段 | 类型 | 主键/索引 | 说明 |
|---|---|---|---|
| id | bigserial | PK | 自增主键 |
| hit_id | varchar(64) | UK | 命中记录 ID |
| transaction_id | varchar(64) | IDX | 交易 ID |
| rule_id | varchar(64) | IDX | 规则 ID |
| rule_name | varchar(128) | - | 规则名称 |
| risk_tag | varchar(128) | IDX | 风险标签 |
| severity | varchar(32) | IDX | 严重度 |
| hit_detail | jsonb | - | 命中详情 |
| created_at | timestamp | IDX | 命中时间 |

### 8.7 `models` 模型表

| 字段 | 类型 | 主键/索引 | 说明 |
|---|---|---|---|
| id | bigserial | PK | 自增主键 |
| model_id | varchar(64) | UK | 模型 ID |
| model_name | varchar(128) | IDX | 模型名称 |
| model_type | varchar(64) | IDX | 模型类型 |
| model_version | varchar(64) | UK | 模型版本 |
| artifact_path | text | - | 模型产物路径 |
| threshold | numeric(10,6) | - | 默认阈值 |
| status | varchar(32) | IDX | online/history |
| created_at | timestamp | IDX | 创建时间 |

### 8.8 `model_metrics` 模型指标表

| 字段 | 类型 | 主键/索引 | 说明 |
|---|---|---|---|
| id | bigserial | PK | 自增主键 |
| model_version | varchar(64) | IDX | 模型版本 |
| auc | numeric(10,6) | - | ROC-AUC |
| ap | numeric(10,6) | - | Average Precision |
| ks | numeric(10,6) | - | KS |
| precision | numeric(10,6) | - | Precision |
| recall | numeric(10,6) | - | Recall |
| f1 | numeric(10,6) | - | F1 |
| top10_recall | numeric(10,6) | - | Top 10% 审核召回 |
| created_at | timestamp | IDX | 创建时间 |

---

## 9. 接口设计

### 9.1 实时交易评分接口

#### `POST /api/v1/transactions/score`

用于接收一笔交易并返回实时风险评分。

#### 请求示例

```json
{
  "transaction_id": "T202605120001",
  "event_time": "2026-05-12T15:30:00+09:00",
  "source_id": "U10001",
  "dest_id": "M90001",
  "card_id": "CARD123456",
  "device_id": "DEV888888",
  "email_domain": "example.com",
  "amount": 1280.50,
  "transaction_type": "wallet_transfer"
}
```

#### 响应示例

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "transaction_id": "T202605120001",
    "fraud_score": 0.962341,
    "risk_level": "high",
    "action": "block",
    "model_version": "hgt_cuda_20260502_v2",
    "thresholds": {
      "low_to_medium": 0.5,
      "medium_to_high": 0.935583
    },
    "explanation_tags": [
      "设备异常",
      "图关系异常",
      "短时高频交易"
    ],
    "hit_rules": [
      {
        "rule_id": "R_FREQ_DEVICE_001",
        "rule_name": "同设备1小时内多笔交易",
        "severity": "medium"
      }
    ],
    "score_latency_ms": 42,
    "scored_at": "2026-05-12T15:30:01+09:00"
  }
}
```

---

### 9.2 交易列表接口

#### `GET /api/v1/transactions`

#### 请求参数

| 参数 | 类型 | 说明 |
|---|---|---|
| transaction_id | string | 交易 ID |
| source_id | string | 用户 ID |
| device_id | string | 设备 ID |
| risk_level | string | low/medium/high |
| action | string | allow/review/block |
| start_time | string | 开始时间 |
| end_time | string | 结束时间 |
| page | int | 页码 |
| page_size | int | 每页数量 |

#### 响应示例

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "total": 1280,
    "page": 1,
    "page_size": 20,
    "items": [
      {
        "transaction_id": "T202605120001",
        "event_time": "2026-05-12T15:30:00+09:00",
        "source_id": "U10001",
        "dest_id": "M90001",
        "amount": 1280.50,
        "fraud_score": 0.962341,
        "risk_level": "high",
        "action": "block",
        "model_version": "hgt_cuda_20260502_v2"
      }
    ]
  }
}
```

---

### 9.3 交易详情接口

#### `GET /api/v1/transactions/{transaction_id}`

返回交易基础信息、评分信息、规则命中、审核信息和图关系摘要。

---

### 9.4 审核任务接口

#### 获取审核列表

`GET /api/v1/reviews`

#### 更新审核状态

`POST /api/v1/reviews/{review_id}/decision`

#### 请求示例

```json
{
  "review_result": "pass",
  "review_comment": "核验交易信息正常，予以放行"
}
```

#### 响应示例

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "review_id": "RV202605120001",
    "transaction_id": "T202605120088",
    "review_status": "已通过",
    "review_result": "pass",
    "final_action": "allow"
  }
}
```

---

### 9.5 规则管理接口

| 接口 | 方法 | 说明 |
|---|---|---|
| `/api/v1/rules` | GET | 查询规则 |
| `/api/v1/rules` | POST | 新建规则 |
| `/api/v1/rules/{rule_id}` | PUT | 编辑规则 |
| `/api/v1/rules/{rule_id}` | DELETE | 删除规则 |
| `/api/v1/rules/{rule_id}/enable` | POST | 启用规则 |
| `/api/v1/rules/{rule_id}/disable` | POST | 停用规则 |
| `/api/v1/rules/simulate` | POST | 规则模拟测试 |

---

### 9.6 图关系分析接口

#### `GET /api/v1/graph/transactions/{transaction_id}`

#### 请求参数

| 参数 | 类型 | 说明 |
|---|---|---|
| depth | int | 关系深度，默认 2 |
| max_nodes | int | 最大节点数 |
| include_risk_path | bool | 是否返回风险路径 |

#### 响应示例

```json
{
  "code": 0,
  "message": "success",
  "data": {
    "nodes": [
      {
        "id": "T202605120001",
        "type": "transaction",
        "label": "交易 T202605120001",
        "risk_level": "high"
      },
      {
        "id": "DEV888888",
        "type": "device",
        "label": "设备 DEV888888",
        "risk_level": "medium"
      }
    ],
    "edges": [
      {
        "source": "T202605120001",
        "target": "DEV888888",
        "type": "used_device"
      }
    ],
    "risk_paths": [
      {
        "path": ["T202605120001", "DEV888888", "U10002", "T202605110009"],
        "explanation": "当前交易使用的设备曾关联其他高风险账户和历史欺诈交易"
      }
    ]
  }
}
```

---

### 9.7 模型管理接口

| 接口 | 方法 | 说明 |
|---|---|---|
| `/api/v1/models` | GET | 模型列表 |
| `/api/v1/models/{model_version}` | GET | 模型详情 |
| `/api/v1/models/online` | GET | 当前线上模型 |
| `/api/v1/models/compare` | GET | 模型指标对比 |

---

### 9.8 错误码设计

| code | 含义 |
|---:|---|
| 0 | 成功 |
| 40001 | 请求字段缺失 |
| 40002 | 字段格式错误 |
| 40003 | 交易 ID 重复 |
| 40401 | 交易不存在 |
| 40402 | 规则不存在 |
| 40403 | 模型不存在 |
| 50001 | 模型服务异常 |
| 50002 | 特征构造失败 |
| 50003 | 数据库写入失败 |
| 50004 | CSV 回放任务失败 |

---

## 10. 前端组件拆分

### 10.1 页面级组件

| 页面 | 组件 |
|---|---|
| DashboardPage | 指标卡、趋势图、风险分布、地区地图 |
| RealtimeMonitorPage | 实时交易流、告警列表、实时趋势 |
| TransactionListPage | 筛选区、交易表格、分页器 |
| TransactionDetailPage | 基础信息、评分结果、规则命中、审核信息 |
| ReviewWorkbenchPage | 审核列表、审核详情、审核操作弹窗 |
| RuleListPage | 规则表格、规则编辑表单 |
| RuleSimulatorPage | 样本输入、规则命中结果、决策结果 |
| GraphAnalysisPage | 搜索框、图谱画布、风险路径面板 |
| ModelManagementPage | 模型列表、模型对比表 |
| ModelMonitoringPage | 模型指标图、数据质量图、延迟图 |
| DataIngestionPage | API 文档、CSV 回放任务表单 |

### 10.2 通用组件

| 组件 | 说明 |
|---|---|
| RiskBadge | 展示低/中/高风险 |
| ActionBadge | 展示 allow/review/block |
| ScoreGauge | 风险分仪表盘 |
| RuleHitTag | 规则命中标签 |
| ModelVersionTag | 模型版本标签 |
| TransactionSearchForm | 交易查询表单 |
| TimeRangePicker | 时间范围选择 |
| MetricCard | 指标卡 |
| GraphCanvas | 图关系画布 |
| JsonViewer | 展示原始 payload 或规则条件 |

---

## 11. 非功能需求

### 11.1 性能要求

| 项目 | 要求 |
|---|---|
| 单笔评分接口平均延迟 | 演示环境 ≤ 200ms |
| P95 延迟 | 演示环境 ≤ 500ms |
| 实时交易流刷新 | 1-3 秒刷新一次 |
| 大屏指标刷新 | 5 秒刷新一次 |
| 交易列表查询 | 常规筛选 ≤ 2 秒 |
| 图关系查询 | 二度关系 ≤ 3 秒 |

### 11.2 可用性要求

| 项目 | 要求 |
|---|---|
| 模型服务异常 | 返回兜底错误，不写入错误评分 |
| 字段缺失 | 返回字段校验错误 |
| CSV 回放失败 | 记录失败原因，允许重新运行 |
| Redis 不可用 | 可退化为数据库查询，但实时性下降 |
| 数据库异常 | 前端提示系统异常 |

### 11.3 可解释性要求

每笔中高风险交易至少展示：

1. 模型风险分；
2. 风险等级；
3. 处置动作；
4. 命中规则；
5. 风险标签；
6. Top 风险因子；
7. 图关系摘要。

---

## 12. 验收标准

### 12.1 业务验收

| 编号 | 验收项 | 标准 |
|---|---|---|
| A01 | 实时评分 | 输入交易后能返回 fraud_score、risk_level、action |
| A02 | 风险分层 | 阈值按默认配置正确划分低/中/高风险 |
| A03 | 高风险拦截 | score ≥ 0.935583 时处置为 block |
| A04 | 中风险审核 | 0.5 ≤ score < 0.935583 时进入审核工作台 |
| A05 | 审核通过 | 审核通过后交易状态变为 allow |
| A06 | 审核拒绝 | 审核拒绝后交易状态保持拒绝 |
| A07 | 规则命中 | 能展示命中规则和风险标签 |
| A08 | 图分析 | 输入交易 ID 能展示实体关系和风险路径 |
| A09 | 模型对比 | 能展示 HGT/GNN 与旧图时序基线指标对比 |
| A10 | CSV 回放 | 能按时间顺序模拟交易流入 |

### 12.2 技术验收

| 编号 | 验收项 | 标准 |
|---|---|---|
| T01 | API 接口 | 核心接口可通过 Swagger 或 Postman 调通 |
| T02 | 数据入库 | 交易、评分、规则命中、审核任务正常落库 |
| T03 | Redis 缓存 | 实时大屏指标可通过缓存聚合 |
| T04 | 模型服务 | 可加载当前最佳模型产物并返回评分 |
| T05 | 前端路由 | 11 个核心页面可访问 |
| T06 | 错误处理 | 字段缺失、模型异常、交易不存在均有明确错误码 |
| T07 | 图关系 | 节点、边、风险路径数据结构正确 |
| T08 | 监控指标 | 模型效果、数据质量、延迟指标可展示 |

---

## 13. 后续规划

| 方向 | 说明 |
|---|---|
| 业务阈值优化 | 引入误杀成本、拒付金额、人工审核容量和收益函数，替代单纯 F1 阈值 |
| 规则与模型融合 | 从“规则只解释”升级为强规则优先或模型规则加权融合 |
| 图数据库接入 | 将图节点和边导入 Neo4j 或其他图数据库 |
| 在线 A/B 实验 | 支持不同模型版本、不同阈值策略的线上对比 |
| 模型漂移治理 | 建立 PSI、特征分布、样本反馈、重训触发机制 |
| 审核反馈闭环 | 将审核通过/拒绝结果沉淀为模型再训练标签 |
| 生产级实时链路 | 从 FastAPI + Redis 演示架构升级为 Kafka + Flink + 模型服务 + 策略引擎 |

---

## 14. 结论

本 PRD 将当前离线 HGT/GNN 欺诈检测模型产品化为一个完整的实时交易风控平台。首版平台以业务演示和开发落地为目标，重点完成：

1. 实时交易评分；
2. 低/中/高风险分层；
3. `allow / review / block` 三段式处置；
4. 中风险人工审核；
5. 高风险直接拦截；
6. 规则命中解释；
7. 图关系风险路径分析；
8. 模型管理和监控；
9. API 接入与 CSV 回放双数据源。

该平台既能展示当前模型的高性能结果，也能清晰体现模型从离线训练到实时风控业务系统上线的完整产品闭环。
