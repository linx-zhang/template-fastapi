# template-fastapi

## 本地启动

需要 Python 3、uv、Make 和 Docker Compose v2。所有 `make` 命令从仓库根目录执行。

```sh
make setup
make dev
```

`make setup` 首次从 `.env.example` 生成本地 `.env` 和随机密钥，启动 PostgreSQL、PgBouncer 和 Redis，在 `.venv` 安装锁定依赖并迁移。重复执行不会替换已有配置。请保留与本地数据库卷对应的 `.env`，已有数据库不会因修改环境变量而更新密码。

- `make dev PORT=8090` 临时覆盖 Web 端口。`/health/live` 检查进程，`/health/ready` 检查数据库和缓存。
- `make check` 执行 Ruff、迁移一致性检查和 pytest。只对本地开发库或 CI 测试库运行。
- `make worker` 在另一个终端启动任务消费者。缓存和队列共用 Redis，分别使用 database 1 和 0。
- 先用 Ctrl+C 停止本地开发进程，再用 `make down` 移除本项目的容器和网络，保留数据库卷。

默认访问 [OpenAPI 文档](http://127.0.0.1:8040/docs)。本地 PostgreSQL 端口 15432，PgBouncer 端口 16432，Redis 端口 16379。运行时经 PgBouncer；Alembic 直连 PostgreSQL。

## 应用结构

- `app/main.py` 负责组装、请求 ID、日志和生命周期；`app/core/` 管理环境配置、数据库会话和 Redis 缓存。
- `app/modules/notes/` 演示单表 list/create/get/patch/delete。列表返回 `{items,total,limit,offset}`，删除成功返回 204。错误响应保留 HTTP 状态码，并返回 `code`、`message`、`request_id`；校验失败另附 `errors`。示例没有鉴权，公开部署前移除或限制访问。
- `app/worker.py` 是 arq 入口，已注册无副作用的 `ping`。新任务放在所属模块的 `tasks.py` 并显式注册，定时任务使用 arq cron。
- 新模型在 `migrations/env.py` 注册。用 `uv run alembic revision --autogenerate -m 描述` 生成迁移，审阅后执行 `make migrate`。

移除示例时删除 notes 路由注册、模块、`tests/test_notes.py` 和迁移环境中的模型导入。已有数据库应新增迁移处理旧表，不改写已应用的迁移。

## 从模板创建应用

仓库根目录就是 FastAPI 项目目录。修改 `pyproject.toml` 中的项目名，执行 `uv lock`，再按新应用的需要更新 README 和 `AGENTS.md`。用 `make setup` 初始化后运行 `make check` 验证。

Compose 只提供本地基础设施。`.github/workflows/ci.yml` 执行应用检查，不负责部署。
