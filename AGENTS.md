# template-fastapi · Agent 工作约定

本文件适用于整个仓库。以下是目标架构，不代表功能已经实现。开工前核对现有代码、README 和依赖，只做当前任务要求的部分。每个阶段都要能独立启动、验证和交接。

## 提交红线

- **提交信息禁止带 AI 工具署名 trailer**。禁止 `Co-authored-by: Grok Build`、`Co-authored-by: Cursor`、`Co-authored-by: Claude` 及同类工具署名、生成声明或联名尾行。唯一作者为 `Linx <133340140+linx-zhang@users.noreply.github.com>`。
- 仅在用户要求时提交或推送。提交前检查 `git diff --cached`、`git var GIT_AUTHOR_IDENT` 和拟提交消息全文，关闭工具自动署名。身份不符时停止，不改全局 Git 配置。
- 有历史时，提交前执行 `git log -1 --pretty=%B` 查看上一条消息；空仓库首次提交跳过。提交后、推送前再执行一次，并用 `git log -1 --pretty='%an <%ae>'` 核对实际作者。发现异常立即停止推送。
- 2026-12-17 曾因署名问题重写两个仓库的历史。若问题已进入 `main`，追加提交无法清除旧消息。先报告，未经明确授权禁止改写历史；仅最新一条有误时，修复才考虑 amend 和 `git push --force-with-lease`。

## 架构边界

本模板只维护一个 FastAPI 应用及其运行所需的组件。仓库根目录就是应用根目录，所有路径和命令均以此为准。不要为其他应用预留目录或规定产品仓库的组织方式。

采用模块化单体。Web、后台任务和定时调度复用同一代码库和镜像，按职责分进程运行。运行时默认依赖 Web、PostgreSQL、PgBouncer、Redis 和 S3 兼容对象存储。迁移和测试事务直连 PostgreSQL。任务队列、缓存和会话共用 Redis 实例，使用不同 database，配置分开。

配置从环境变量读取，只提交无敏感值的 `.env.example`，不预置管理员口令。用 `uv` 管理 `pyproject.toml`、`uv.lock` 和项目内 `.venv`。

- **应用入口**：FastAPI + Uvicorn。`app/main.py` 负责应用组装、路由注册和 lifespan。`app/core/` 只放跨模块基础设施：Pydantic Settings、日志、异常映射、OpenAPI、CORS、数据库、会话和对象存储客户端。
- **鉴权**：浏览器会话使用 HttpOnly cookie，会话数据放在 Redis。写请求校验 CSRF。不要把会话或令牌放进 `localStorage`。CORS 只允许 `CORS_ALLOWED_ORIGINS` 中的明确来源，并开启凭证。
- **业务模块**：`app/modules/<feature>/` 按业务划分。`router.py` 处理 HTTP、鉴权依赖和状态码，`schemas.py` 定义 Pydantic 输入输出，`services.py` 承载用例与事务，`models.py` 定义持久化模型。单表资源固定提供 list/create/get/patch/delete：列表分页且 `limit` 上限 100，PATCH 只用 `exclude_unset=True`，删除成功返回 204。业务表默认带 `created_at`、`updated_at`、`deleted_at`。软删除表上的唯一字段使用 `WHERE deleted_at IS NULL` 的部分唯一索引。复杂查询再抽到 `queries.py`，不预建通用 CRUD 基类。
- **错误响应**：HTTP 状态码保持语义。仅错误响应返回 `code`、`message`、`request_id`；校验失败另附 `errors` 字段映射。成功响应直接返回资源或分页对象。OpenAPI 使用同一套 `ErrorResponse`。
- **对象存储**：文件直传 S3 兼容服务，应用不转发文件字节。数据库保存对象键、所有者、大小、类型、状态和配额占用。上传先占配额，complete 时用 HEAD 核对后再标记完成。业务模块通过 `mark_attached` / `release_attachment` 挂接文件；`attached` 对象不能直接删除。清理任务删除过期未完成上传。
- **对外 HTTP**：进程内共用 `app.core.http.OutboundHttp`。Web 生命周期创建并关闭 `app.state.http`，worker 按任务自行创建和关闭。设置超时，不跟随重定向。业务代码不要临时创建 `httpx.AsyncClient`。
- **任务状态**：Web 生命周期创建并关闭 `app.state.queue`。提交成功后再入队。业务行记录 `queued`、`running`、`succeeded`、`failed`；进行中用 `app.core.jobs.is_active()` 判断。worker 读取对象内容时使用 `storage.get_object_bytes()`。
- **依赖方向**：HTTP 和任务入口都调用服务层。服务层不依赖 `Request`、`Depends`、`HTTPException` 或 arq 上下文。跨模块通过公开用例协作，不直接修改其他模块的表。
- **持久化**：SQLAlchemy 2 异步接口 + asyncpg，Alembic 负责迁移。运行时经 PgBouncer，使用 `NullPool`，并关闭 asyncpg/SQLAlchemy prepared statement cache。Alembic 直连 PostgreSQL。每个请求或任务独享 `AsyncSession`，并发协程不共享会话。事务由用例统一提交或回滚，不在查询函数中提交。
- **缓存**：使用 `redis.asyncio`，默认 `CACHE_URL` 指向 Redis database 1。arq 队列使用 database 0。缓存不是业务数据的唯一来源。

## 后台任务

- 需要跨进程执行、重试或定时运行的工作使用 **arq + Redis**。`app/worker.py` 集中注册任务和定时计划，模块内 `tasks.py` 负责参数转换、资源获取和用例调用。FastAPI `BackgroundTasks` 仅用于进程退出时允许丢失的短任务。
- 数据提交成功后再入队，只传可序列化的标识和必要参数。
- 任务按可能重复执行设计，明确幂等条件、超时、有限重试和失败日志。必须保证投递的场景使用事务发件箱，不能假设数据库提交与 Redis 入队是原子的。

## 补全顺序与验收

1. **先跑通服务**：提供统一启动入口、结构化日志、请求 ID、存活与就绪检查。存活检查不访问外部服务，就绪检查只检查必需依赖。
2. **跑通一个完整用例**：用一个可整体移除的示例模块串起 `/api/v1`、OpenAPI、参数校验、错误响应、事务与迁移。用 pytest + HTTPX 覆盖成功、校验失败和事务回滚。
3. **按需接入任务**：Redis 已随缓存启动。另开终端运行 worker。验证真实入队、消费和重复执行。
4. **交付给下一个项目**：README 记录改名、配置、迁移、启动、测试和删除示例的步骤。CI 从干净环境执行 `uv sync --locked`、Ruff、空库迁移和测试，并启动 PostgreSQL、PgBouncer、Redis 与本地 S3 服务。只记录已验证的命令，交接时说明未验证项。

不默认引入具体业务、完整权限中心、微服务拆分或空目录占位。替换核心组件前先说明需求、替代方案和迁移影响，取得确认后同步更新本文件。
