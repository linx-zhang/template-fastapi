# template-fastapi

## 本地启动

需要 Python 3、uv、Make 和 Docker Compose v2。所有 `make` 命令从仓库根目录执行。

```sh
make setup
uv run python -m app.cli create-user --username linx
make dev
```

`make setup` 首次从 `.env.example` 生成本地 `.env` 和随机密钥，启动 PostgreSQL、PgBouncer、Redis 和本地 S3 服务，在 `.venv` 安装锁定依赖、迁移并创建私有桶。重复执行不会替换已有配置。已有 `.env` 需要自行补上新增变量。请保留与本地数据库卷对应的 `.env`，已有数据库不会因修改环境变量而更新密码。

- `make dev PORT=8090` 临时覆盖 Web 端口。`/health/live` 检查进程，`/health/ready` 检查数据库、缓存和对象存储。
- `make check` 执行 Ruff、迁移一致性检查和 pytest。只对本地开发库或 CI 测试库运行。
- `make worker` 在另一个终端启动任务消费者。缓存、队列和会话共用 Redis，分别使用 database 1、0 和 2。
- 先用 Ctrl+C 停止本地开发进程，再用 `make down` 移除本项目的容器和网络，保留数据卷。

默认访问 [OpenAPI 文档](http://127.0.0.1:8040/docs)。本地 PostgreSQL 端口 15432，PgBouncer 端口 16432，Redis 端口 16379，S3 API 端口 19100。运行时经 PgBouncer；Alembic 直连 PostgreSQL。

登录使用 HttpOnly 会话 cookie。浏览器先 `GET /api/v1/auth/csrf`，之后写请求带上 `X-CSRF-Token`。不要把会话放进 `localStorage`。`CORS_ALLOWED_ORIGINS` 只列出明确的前端来源。

## 应用结构

- `app/main.py` 负责组装、请求 ID、CORS、日志和生命周期；`app/core/` 管理配置、会话、错误响应、OpenAPI、S3 客户端、对外 HTTP 客户端和任务状态。
- `app/modules/accounts/` 提供登录、当前用户和用户创建命令。
- `app/modules/notes/` 演示需登录的单表 list/create/get/patch/delete。`slug` 只在未删除行中唯一。列表返回 `{items,total,limit,offset}`，删除成功返回 204。错误响应保留 HTTP 状态码，并返回 `code`、`message`、`request_id`；校验失败另附 `errors`。
- `app/modules/assets/` 用数据库记录对象元数据和配额。客户端先申请上传，再直传 S3，最后调用 complete。服务端用 HEAD 核对大小和类型后才把状态改为 `uploaded`。业务模块通过 `mark_attached` / `release_attachment` 挂接或释放文件；仍处于 `attached` 的对象不能直接删除。
- 调用外部 HTTP 服务时使用 `request.app.state.http`，不要在业务代码里临时创建客户端。超时由 `HTTP_TIMEOUT_SECONDS` 控制，默认 10 秒。超时和连不上分别对应 `OutboundTimeout`、`OutboundUnavailable`。
- 数据提交成功后，用 `request.app.state.queue.enqueue_job()` 入队。后台任务把业务行状态写成 `queued`、`running`、`succeeded` 或 `failed`，并用 `app.core.jobs.is_active()` 判断是否仍在进行。服务端读取对象字节时使用 `storage.get_object_bytes()`。
- `app/worker.py` 是 arq 入口，已注册 `ping` 和存储清理任务。新任务放在所属模块的 `tasks.py` 并显式注册。
- 新模型在 `migrations/env.py` 注册。用 `uv run alembic revision --autogenerate -m 描述` 生成迁移，审阅后执行 `make migrate`。

官方 `minio/minio` 镜像目前无法拉取。本地 Compose 使用兼容 MinIO/S3 API 的 `pgsty/silo`。生产环境把 `S3_ENDPOINT_URL` 换成真实 S3 或自建兼容服务即可。

移除示例时删除 notes、assets 的路由注册、模块、对应测试和迁移环境中的模型导入。已有数据库应新增迁移处理旧表，不改写已应用的迁移。

## 镜像

```sh
docker build -t template-fastapi .
```

镜像以非 root 用户运行 Uvicorn。数据库、缓存和对象存储由部署环境提供，不打进应用镜像。

## 从模板创建应用

仓库根目录就是 FastAPI 项目目录。修改 `pyproject.toml` 中的项目名，执行 `uv lock`，再按新应用的需要更新 README 和 `AGENTS.md`。用 `make setup` 初始化后运行 `make check` 验证。

Compose 只提供本地基础设施。`.github/workflows/ci.yml` 执行应用检查，不负责部署。
