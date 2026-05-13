# 实时交易欺诈检测平台

面向业务演示、贴近真实开发的泛金融实时交易风控平台。平台按 `实时交易欺诈检测平台_PRD.md` 实现前后端分离架构，覆盖管理驾驶舱、实时监控、交易查询、交易详情、人工审核、规则管理、规则模拟、图关系分析、模型管理、模型监控和数据接入。

## 技术栈

- 后端：FastAPI、SQLAlchemy、Alembic、PostgreSQL、Redis。
- 前端：React、TypeScript、Ant Design、Recharts、Vite。
- 部署：Docker Compose，包含 `postgres`、`redis`、`backend`、`frontend`。
- 模型产物：已复制当前最佳 HGT/CUDA 最小可演示集合到 `data/model_artifacts/hgt_cuda_20260502_v2/`。

## 模型与数据说明

本平台首版使用 artifact-backed 演示策略：

- 历史交易、驾驶舱、实时监控、CSV 回放使用真实 HGT `scores.csv` 分数。
- 当前线上模型展示为 `hgt_cuda_20260502_v2`，阈值为 `0.935583`。
- 手动提交的新交易使用可解释演示 scorer 兜底，保持 PRD 的字段、阈值、风险分层和处置动作一致。
- 规则首版只作为解释、展示、筛选、告警和审核辅助，不覆盖模型决策。

已复制的产物：

```text
data/model_artifacts/hgt_cuda_20260502_v2/
├─ metrics.json
├─ scores.csv
├─ gnn_model.pt
├─ gnn_config.json
└─ feature_schema.json
```

当前最佳 HGT/CUDA 指标来自 `metrics.json`：

| 指标 | 数值 |
| --- | ---: |
| ROC-AUC | 0.968548 |
| AP | 0.746834 |
| KS | 0.825646 |
| F1 | 0.717888 |
| Top 10% 审核召回 | 0.894193 |

## 本地运行

### Docker Compose

需要先安装 Docker、Node/npm 由 Docker 镜像内处理。

```powershell
docker compose up --build
```

访问地址：

- 前端平台：http://127.0.0.1:5173
- 后端 Swagger：http://127.0.0.1:8000/docs
- 健康检查：http://127.0.0.1:8000/health

### 后端单独运行

当前机器可用 Python 路径时，可以用 SQLite 跑后端演示和测试：

```powershell
python -m pip install -r backend\requirements.txt
$env:PYTHONPATH = "backend"
$env:DATABASE_URL = "sqlite:///./data/runtime/fraud_platform.sqlite3"
$env:ARTIFACT_DIR = "data/model_artifacts/hgt_cuda_20260502_v2"
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

首次启动会自动建表并导入 HGT 分数种子数据。

## 前端页面

| 页面 | 路由 |
| --- | --- |
| 管理驾驶舱 | `/dashboard` |
| 实时监控大屏 | `/realtime-monitor` |
| 交易列表 | `/transactions` |
| 交易详情 | `/transactions/:id` |
| 人工审核工作台 | `/reviews` |
| 规则列表 | `/rules` |
| 规则模拟测试 | `/rules/simulator` |
| 图关系分析 | `/graph-analysis` |
| 模型管理 | `/models` |
| 模型监控 | `/model-monitoring` |
| 数据接入管理 | `/data-ingestion` |

界面采用混合风格：日常后台为浅色企业风控工作台，实时大屏为深色高对比监控布局。视觉参考包括 Stripe Radar Analytics、Dojah Flow Dashboard、Outseer Platform、Mastercard Transaction Fraud Monitoring 和 SpyFi Financial Fraud Intelligence Dashboard。

## API

所有业务接口统一返回：

```json
{
  "code": 0,
  "message": "success",
  "data": {}
}
```

核心接口：

- `POST /api/v1/transactions/score`
- `GET /api/v1/transactions`
- `GET /api/v1/transactions/{transaction_id}`
- `GET /api/v1/reviews`
- `POST /api/v1/reviews/{review_id}/decision`
- `GET /api/v1/rules`
- `POST /api/v1/rules`
- `PUT /api/v1/rules/{rule_id}`
- `DELETE /api/v1/rules/{rule_id}`
- `POST /api/v1/rules/{rule_id}/enable`
- `POST /api/v1/rules/{rule_id}/disable`
- `POST /api/v1/rules/simulate`
- `GET /api/v1/graph/transactions/{transaction_id}`
- `GET /api/v1/models`
- `GET /api/v1/models/online`
- `GET /api/v1/models/compare`
- `GET /api/v1/model-monitoring/summary`
- `GET /api/v1/replay-tasks`
- `POST /api/v1/replay-tasks`
- `POST /api/v1/replay-tasks/{task_id}/start`

主要错误码：

| code | 含义 |
| ---: | --- |
| 40001 | 请求字段缺失 |
| 40002 | 字段格式错误 |
| 40003 | 交易 ID 重复 |
| 40401 | 交易或审核任务不存在 |
| 40402 | 规则不存在 |
| 40403 | 模型不存在 |
| 50004 | CSV 回放任务失败 |

## 验收映射

| PRD 验收项 | 实现位置 |
| --- | --- |
| A01 实时评分 | `POST /api/v1/transactions/score` |
| A02 风险分层 | `app.scoring.classify_score`，默认阈值 0.5 / 0.935583 |
| A03 高风险拦截 | `score >= 0.935583` 返回 `block` |
| A04 中风险审核 | `0.5 <= score < 0.935583` 自动创建 `review_tasks` |
| A05 审核通过 | `POST /reviews/{review_id}/decision`，`pass` 更新为 `allow` |
| A06 审核拒绝 | `reject` 更新为 `block` |
| A07 规则命中 | `rule_hit_records`、交易详情、模拟测试、风险原因排行 |
| A08 图分析 | `GET /graph/transactions/{transaction_id}` 和 `/graph-analysis` |
| A09 模型对比 | `GET /models/compare` 和 `/models` |
| A10 CSV 回放 | `POST /replay-tasks` 与 `POST /replay-tasks/{id}/start` |
| T01 API 接口 | FastAPI Swagger `/docs` |
| T02 数据入库 | SQLAlchemy 表模型和启动 seed |
| T03 Redis 缓存 | `app.cache.cached`，Redis 不可用时回退数据库查询 |
| T04 模型服务 | HGT artifact-backed 分数 + 新交易演示 scorer |
| T05 前端路由 | React Router 11 个核心页面 |
| T06 错误处理 | `app.errors` 统一 PRD 错误码 |
| T07 图关系 | `graph_relations` 和图分析响应结构 |
| T08 监控指标 | `/model-monitoring/summary` 和模型监控页 |

## 测试

```powershell
python -m pytest -q
python -m compileall backend
```

如果要验证前端构建，需要安装 Node/npm 后执行：

```powershell
cd frontend
npm install
npm run build
```
