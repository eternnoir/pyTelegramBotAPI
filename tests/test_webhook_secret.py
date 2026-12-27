import asyncio
import hmac
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize("header, status", [
    (None, 403),
    (b"", 403),
    (b"incorrect", 403),
    (b"\xe9", 403),
    (b"test-token", 200),
])
def test_webhook_secret_verification(asynchronous, header, status):
    pytest.importorskip("fastapi")
    pytest.importorskip("uvicorn")
    from starlette.requests import Request
    from telebot.ext.aio.webhooks import AsyncWebhookListener
    from telebot.ext.sync.webhooks import SyncWebhookListener

    listener_class = AsyncWebhookListener if asynchronous else SyncWebhookListener
    listener = listener_class.__new__(listener_class)
    dispatch = AsyncMock() if asynchronous else Mock()
    listener._bot = SimpleNamespace(process_new_updates=dispatch)
    listener._secret_token = "test-token"

    headers = [(b"content-type", b"application/json")]
    if header is not None:
        headers.append((b"x-telegram-bot-api-secret-token", header))
    request = Request({"type": "http", "headers": headers})
    payload = {"update_id": 1}

    async def process_async_update():
        response = await listener.process_update(request, payload)
        await asyncio.sleep(0)
        return response

    with patch("hmac.compare_digest", wraps=hmac.compare_digest) as compare:
        if asynchronous:
            response = asyncio.run(process_async_update())
        else:
            response = listener.process_update(request, payload)

        assert response.status_code == status
        assert dispatch.call_count == int(status == 200)
        if header is not None:
            compare.assert_called_once_with(header.decode("latin-1").encode(), b"test-token")
