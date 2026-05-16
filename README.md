# 实时交易欺诈检测平台

面向业务演示、贴近真实开发的泛金融实时交易风控平台。平台按 `实时交易欺诈检测平台_PRD.md` 实现前后端分离架构，覆盖管理驾驶舱、实时监控、交易查询、交易详情、人工审核、规则管理、规则模拟、图关系分析、模型管理、模型监控和数据接入。

## 技术栈

- 后端：FastAPI、SQLAlchemy、Alembic。默认使用 SQLite，可通过环境变量切换到宿主机 PostgreSQL。
- 前端：React、TypeScript、Ant Design、Recharts、Vite。
- 缓存：默认读取宿主机 Redis；Redis 不可用时自动回退到数据库查询，不阻塞启动。
- 部署：本地使用 Python + Node.js 直接启动，服务器使用 systemd + nginx。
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

ECS 分支需要随代码提交运行所需的模型/数据产物。新增或替换 `ARTIFACT_DIR` 时，需要同步提交对应目录；`data/runtime/`、日志、缓存和本地数据库仍然作为运行时生成物保留在忽略列表中。

当前最佳 HGT/CUDA 指标来自 `metrics.json`：

| 指标 | 数值 |
| --- | ---: |
| ROC-AUC | 0.968548 |
| AP | 0.746834 |
| KS | 0.825646 |
| F1 | 0.717888 |
| Top 10% 审核召回 | 0.894193 |

## 环境要求

- Python 3.12 或更高版本。
- Node.js 22 和 npm 10 或更高版本。
- 服务器部署时需要 Linux、systemd 和 nginx。
- 可选：Redis 7+、PostgreSQL 16+。

## 环境变量

建议从仓库根目录复制一份配置文件：

```powershell
Copy-Item .env.example .env
```

默认变量如下：

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./data/runtime/fraud_platform.sqlite3` | 最小可运行路径；首次启动自动建表并导入种子数据。 |
| `REDIS_URL` | `redis://127.0.0.1:6379/0` | Redis 未启动时缓存自动降级，不影响接口可用性。 |
| `ARTIFACT_DIR` | `data/model_artifacts/hgt_cuda_20260502_v2` | 模型产物目录。 |
| `SEED_ON_STARTUP` | `true` | 启动时自动导入演示数据。 |
| `SEED_LIMIT` | `5000` | 启动种子导入上限。 |
| `VITE_API_BASE_URL` | `/api/v1` | 前端生产环境默认通过同源路径访问 API，不需要填写 ECS 公网 IP。 |
| `VITE_DEV_PROXY_TARGET` | `http://localhost:8000` | 仅用于 `npm run dev` 的本地开发代理目标。 |
| `VITE_DEV_SERVER_HOST` | `0.0.0.0` | 前端开发服务器监听地址。 |
| `VITE_DEV_SERVER_PORT` | `5173` | 前端开发服务器端口。 |

说明：

- 根目录 `.env` 同时作为后端配置和前端 Vite 环境变量来源。
- 生产部署默认保持 `VITE_API_BASE_URL=/api/v1`，由 nginx 统一把 `/api` 反代到本机后端；不要把它改成 `http://<ECS公网IP>:8504/api/v1`，除非你明确不再走同源反代。
- `VITE_DEV_PROXY_TARGET` 只影响本地 `npm run dev`，如果你把后端调试端口改成其他值，需要同步修改这一项。

如果服务器已经安装宿主机 PostgreSQL 或 Redis，可以在 `.env` 中改为：

```dotenv
DATABASE_URL=postgresql+psycopg://fraud:fraud@localhost:5432/fraud_platform
REDIS_URL=redis://localhost:6379/0
```

## 本地调试

### 1. 安装后端依赖

在仓库根目录执行：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
Copy-Item .env.example .env -Force
```

### 2. 启动后端

继续在仓库根目录执行：

```powershell
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --app-dir backend --host localhost --port 8000
```

首次启动会自动建表并导入 HGT 分数种子数据。

### 3. 启动前端

打开第二个终端，进入前端目录执行：

```powershell
Set-Location frontend
npm install
npm run dev
```

访问地址：

- 前端平台：<http://localhost:5173>
- 后端 Swagger：<http://localhost:8000/docs>
- 健康检查：<http://localhost:8000/health>

### 4. 构建前端产物

需要发布或预览静态资源时执行：

```powershell
Set-Location frontend
npm run build
npm run preview
```

生产预览默认使用 Vite 的 preview 服务，仅用于本机检查构建结果；正式部署请使用下方的 nginx + systemd 方案。

## 阿里云 ECS 部署

以下样板适用于阿里云 ECS Linux 服务器，默认部署目录为 `/srv/realtime-fraud-platform`。如果你的目录、用户或虚拟环境路径不同，需要同步修改 [deploy/systemd/realtime-fraud-platform-backend.service](deploy/systemd/realtime-fraud-platform-backend.service) 和 [deploy/nginx/realtime-fraud-platform.conf](deploy/nginx/realtime-fraud-platform.conf)。

在下面所有示例地址中，`<ECS公网IP>` 是占位符。部署时必须先把它替换成阿里云 ECS 控制台显示的实际公网 IP；如果实例当前没有公网 IP 或 EIP，需要先在阿里云侧完成分配与绑定。

最终远程访问地址：`http://<ECS公网IP>:8504`

本机调试地址：

- 前端站点：<http://localhost:8504>
- 后端 Swagger：<http://localhost:8000/docs>
- 健康检查：<http://localhost:8000/health>

公网开放范围：

- 仅开放前端站点入口 `http://<ECS公网IP>:8504`
- 后端 `8000` 端口、Swagger 和 `/health` 仅保留服务器本机调试使用，不直接对公网开放

### 1. 准备服务器环境

- 确认 ECS 已安装 Python 3.12+、Node.js 22+、npm 10+、nginx 和 systemd。
- 把仓库上传或拉取到 `/srv/realtime-fraud-platform`。
- 如果你需要 PostgreSQL 或 Redis，请先在 ECS 上安装并启动这些服务；否则可直接使用默认 SQLite。

### 2. 准备运行环境

```bash
cd /srv/realtime-fraud-platform
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install -r backend/requirements.txt
cp .env.example .env
```

按需编辑 `.env`。如果只需要最小可运行环境，可以继续使用 SQLite；如果已经安装宿主机 PostgreSQL 或 Redis，再修改相应连接串。

### 3. 构建前端

```bash
cd /srv/realtime-fraud-platform/frontend
npm install
npm run build
```

构建后的静态文件会输出到 `frontend/dist/`，由 nginx 直接提供。

### 4. 安装并启动后端 systemd 服务

```bash
sudo cp /srv/realtime-fraud-platform/deploy/systemd/realtime-fraud-platform-backend.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now realtime-fraud-platform-backend
sudo systemctl status realtime-fraud-platform-backend
```

推荐额外校验一次 unit 文件：

```bash
sudo systemd-analyze verify /etc/systemd/system/realtime-fraud-platform-backend.service
```

该服务默认把后端绑定到 `127.0.0.1:8000`，这是刻意设计，用于避免后端 API 和 Swagger 直接暴露到 ECS 公网。

### 5. 安装并启用 nginx 站点

```bash
sudo cp /srv/realtime-fraud-platform/deploy/nginx/realtime-fraud-platform.conf /etc/nginx/sites-available/realtime-fraud-platform.conf
sudo ln -sf /etc/nginx/sites-available/realtime-fraud-platform.conf /etc/nginx/sites-enabled/realtime-fraud-platform.conf
sudo nginx -t
sudo systemctl reload nginx
```

如果服务器使用其他 nginx 目录布局，请按发行版调整复制路径。默认配置会监听 `8504` 端口，把 `/api` 代理到 `127.0.0.1:8000`，把 `/health` 限制为仅本机访问，其余请求直接返回 `frontend/dist/` 中的静态资源。

### 6. 放行阿里云安全组和服务器防火墙

需要同时满足下面两项，否则浏览器无法从外网访问：

1. 在阿里云 ECS 安全组入方向规则中放行 `TCP 8504`。
2. 如果服务器启用了本机防火墙，也要放行 `8504/tcp`。

常见示例：

```bash
# Ubuntu / Debian (ufw)
sudo ufw allow 8504/tcp

# CentOS / RHEL / Rocky / AlmaLinux (firewalld)
sudo firewall-cmd --permanent --add-port=8504/tcp
sudo firewall-cmd --reload
```

### 7. 部署验证

先在 ECS 本机验证：

```bash
curl http://127.0.0.1:8000/health
curl -I http://127.0.0.1:8504
```

再从你的本地电脑浏览器访问：

- `http://<ECS公网IP>:8504`

如果你需要从本地电脑临时查看 Swagger，又不想把 `8000` 暴露到公网，可以建立 SSH 隧道：

```bash
ssh -L 8000:127.0.0.1:8000 <用户名>@<ECS公网IP>
```

建立隧道后，在你自己的浏览器打开 `http://localhost:8000/docs` 即可。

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

后端测试与语法校验：

```powershell
python -m pytest -q
python -m compileall backend
```

前端构建校验：

```powershell
Set-Location frontend
npm install
npm run build
```

服务器配置校验：

```bash
sudo systemd-analyze verify /etc/systemd/system/realtime-fraud-platform-backend.service
sudo nginx -t
```
