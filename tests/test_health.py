async def test_health(client):
    live = await client.get("/health/live")
    ready = await client.get("/health/ready")
    assert live.status_code == ready.status_code == 200
    assert live.headers["x-request-id"] != ready.headers["x-request-id"]


async def test_database_down(client, monkeypatch):
    def unavailable():
        raise ConnectionError

    from app.main import app

    monkeypatch.setattr(app.state, "sessions", unavailable)
    assert (await client.get("/health/live")).status_code == 200
    assert (await client.get("/health/ready")).status_code == 503


async def test_cache_down(client, monkeypatch):
    async def unavailable():
        raise ConnectionError

    from app.main import app

    monkeypatch.setattr(app.state.cache, "ping", unavailable)
    assert (await client.get("/health/live")).status_code == 200
    assert (await client.get("/health/ready")).status_code == 503


async def test_queue_down(client, monkeypatch):
    async def unavailable():
        raise ConnectionError

    from app.main import app

    monkeypatch.setattr(app.state.queue, "ping", unavailable)
    assert (await client.get("/health/live")).status_code == 200
    assert (await client.get("/health/ready")).status_code == 503


async def test_storage_down(client, monkeypatch):
    def unavailable(*args, **kwargs):
        raise ConnectionError

    monkeypatch.setattr("app.main.bucket_ready", unavailable)
    assert (await client.get("/health/live")).status_code == 200
    assert (await client.get("/health/ready")).status_code == 503
