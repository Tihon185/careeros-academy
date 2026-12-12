import asyncio
import pytest
from fastapi import HTTPException


@pytest.mark.asyncio
async def test_sql_runner_limits_concurrent_postgres_processes(monkeypatch):
    import app.main as main

    monkeypatch.setattr(main, 'SQL_RUNNER_SEMAPHORE', asyncio.Semaphore(2))
    monkeypatch.setattr(main, 'SQL_RUNNER_QUEUE_TIMEOUT_SECONDS', 0.02)
    monkeypatch.setattr(main, 'SQL_RUNNER_EXECUTION_TIMEOUT_SECONDS', 1.0)

    state = {'active': 0, 'max_active': 0}

    class FakeProcess:
        returncode = 0

        async def communicate(self, payload):
            state['active'] += 1
            state['max_active'] = max(state['max_active'], state['active'])
            await asyncio.sleep(0.08)
            state['active'] -= 1
            return b'{"columns": [], "rows": [], "row_count": 0}', b''

    async def fake_create_subprocess_exec(*args, **kwargs):
        return FakeProcess()

    monkeypatch.setattr(main.asyncio, 'create_subprocess_exec', fake_create_subprocess_exec)

    first = asyncio.create_task(main.execute_isolated_postgres('SELECT 1', 'SELECT 1'))
    second = asyncio.create_task(main.execute_isolated_postgres('SELECT 1', 'SELECT 1'))
    await asyncio.sleep(0)
    with pytest.raises(HTTPException) as exc:
        await main.execute_isolated_postgres('SELECT 1', 'SELECT 1')
    assert exc.value.status_code == 429

    results = await asyncio.gather(first, second)
    assert all(result['row_count'] == 0 for result in results)
    assert state['max_active'] == 2
    assert state['active'] == 0
