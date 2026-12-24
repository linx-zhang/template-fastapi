# template-fastapi

## 本地启动

需要 Python 3、uv、Make 和 Docker Compose v2。所有 `make` 命令从仓库根目录执行。

```sh
make setup
make dev
```

`make setup` 首次从 `.env.example` 生成本地 `.env` 和随机密钥，启动 PostgreSQL，在 `backend/.venv` 安装锁定依赖并迁移。重复执行不会替换已有配置。请保留与本地数据库卷对应的 `.env`，已有数据库不会因修改环境变量而更新密码。

- `make dev PORT=8090` 临时覆盖 Web 端口。`/health/live` 检查进程，`/health/ready` 检查数据库。
- `make check` 执行 Ruff、迁移一致性检查和 pytest。只对本地开发库或 CI 测试库运行。
- `make worker` 在另一个终端启动 Redis 和任务消费者。默认 Web 和测试不需要 Redis。
- 先用 Ctrl+C 停止本地开发进程，再用 `make down` 移除本项目的容器和网络，保留数据库卷。

默认访问 [OpenAPI 文档](http://127.0.0.1:8040/docs)。本地 PostgreSQL 端口 15432，Redis 端口 16379。

## 后端边界

- `backend/app/main.py` 负责组装、请求 ID、日志和生命周期；`app/core/` 管理环境配置与数据库会话。
- `backend/app/modules/notes/` 演示路由、Pydantic、事务和 SQLAlchemy 模型。`POST /api/v1/notes` 接收 `{"title":"hello"}`，`GET /api/v1/notes/{id}` 读取。示例没有鉴权，公开部署前移除或限制访问。
- `backend/app/worker.py` 是 arq 入口，已注册无副作用的 `ping`。新任务放在所属模块的 `tasks.py` 并显式注册，定时任务使用 arq cron。
- 新模型在 `backend/migrations/env.py` 注册。进入 `backend/` 后用 `uv run alembic revision --autogenerate -m 描述` 生成迁移，审阅后回到根目录执行 `make migrate`。

移除示例时删除 notes 路由注册、模块、`tests/test_notes.py` 和迁移环境中的模型导入。已有数据库应新增迁移处理旧表，不改写已应用的迁移。

## 作为产品仓库使用

1. 用此模板创建产品仓库，修改 `backend/pyproject.toml` 的项目名，在 `backend/` 执行 `uv lock`，更新 README 和 `AGENT.md`。迁移、依赖和测试随代码一起维护。
2. 需要 React + TypeScript 时，将前端母版的应用源码、配置和锁文件放入同仓库的 `frontend/`，不复制 `.git`、依赖目录、密钥或覆盖根配置。前端保留自己的包管理器、测试和构建产物。开发时代理 `/api`，上线可由网关同域分流。接口变更和调用端在同一 PR 验证。
3. 普通业务先放后端模块，异步工作先放 worker。只有需要独立依赖、扩缩容或故障隔离的服务才放 `services/<name>/`。同仓库不要求同进程、同镜像或同时发布。

Compose 只提供本地基础设施。`.github/workflows/backend.yml` 执行后端检查，不负责部署。
