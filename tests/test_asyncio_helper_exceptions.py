# -*- coding: utf-8 -*-
"""Unit tests for token redaction in `telebot.asyncio_helper` exceptions."""
import asyncio

import aiohttp
from aiohttp import web
import pytest

from telebot import asyncio_helper

DUMMY_BOT_ID = "123456789"
DUMMY_SECRET = "FAKE_SECRET_TOKEN_PART"
DUMMY_TOKEN = f"{DUMMY_BOT_ID}:{DUMMY_SECRET}"


def _run_with_local_server(handler, coro_factory):
    async def runner_coro():
        app = web.Application()
        app.router.add_route("*", "/bot{token}/{method}", handler)
        app.router.add_route("*", "/file/bot{token}/{path:.*}", handler)
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "127.0.0.1", 0)
        await site.start()
        port = site._server.sockets[0].getsockname()[1]

        old_api_url = asyncio_helper.API_URL
        old_file_url = asyncio_helper.FILE_URL
        try:
            asyncio_helper.API_URL = f"http://127.0.0.1:{port}/bot{{0}}/{{1}}"
            asyncio_helper.FILE_URL = f"http://127.0.0.1:{port}/file/bot{{0}}/{{1}}"
            return await coro_factory()
        finally:
            asyncio_helper.API_URL = old_api_url
            asyncio_helper.FILE_URL = old_file_url
            if asyncio_helper.session_manager.session:
                await asyncio_helper.session_manager.session.close()
                asyncio_helper.session_manager.session = None
            await runner.cleanup()

    return asyncio.run(runner_coro())


def test_api_http_exception_does_not_leak_token():
    async def bad_gateway(request):
        return web.Response(status=502, text="Bad Gateway")

    async def call_api():
        with pytest.raises(asyncio_helper.ApiHTTPException) as exc_info:
            await asyncio_helper.get_me(DUMMY_TOKEN)
        return str(exc_info.value)

    message = _run_with_local_server(bad_gateway, call_api)
    assert DUMMY_SECRET not in message
    assert DUMMY_TOKEN not in message
    assert "Bad Gateway" in message


def test_api_invalid_json_exception_does_not_leak_token():
    async def html_response(request):
        return web.Response(status=200, text="<html>not json</html>", content_type="text/html")

    async def call_api():
        with pytest.raises(asyncio_helper.ApiInvalidJSONException) as exc_info:
            await asyncio_helper.get_me(DUMMY_TOKEN)
        return str(exc_info.value)

    message = _run_with_local_server(html_response, call_api)
    assert DUMMY_SECRET not in message
    assert DUMMY_TOKEN not in message
    assert "<html>not json</html>" in message


def test_download_file_http_exception_does_not_leak_token():
    async def not_found(request):
        return web.Response(status=404, text="File not found")

    async def call_download():
        with pytest.raises(asyncio_helper.ApiHTTPException) as exc_info:
            await asyncio_helper.download_file(DUMMY_TOKEN, "photos/missing.jpg")
        return str(exc_info.value)

    message = _run_with_local_server(not_found, call_download)
    assert DUMMY_SECRET not in message
    assert DUMMY_TOKEN not in message
    assert "File not found" in message


def test_exceptions_redact_token_on_direct_instantiation():
    class FakeResponse:
        status = 502
        reason = "Bad Gateway"
        request_info = (
            f"RequestInfo(url=URL('https://api.telegram.org/bot{DUMMY_TOKEN}/getMe'), "
            f"method='GET')"
        )

        def __str__(self):
            return f"<ClientResponse(https://api.telegram.org/bot{DUMMY_TOKEN}/getMe) [200 OK]>"

    resp = FakeResponse()

    http_exc = asyncio_helper.ApiHTTPException("getMe", resp)
    assert DUMMY_SECRET not in str(http_exc)
    assert f"/bot{DUMMY_BOT_ID}:{{TOKEN}}/getMe" in str(http_exc)

    json_exc = asyncio_helper.ApiInvalidJSONException("getMe", resp)
    assert DUMMY_SECRET not in str(json_exc)
    assert f"/bot{DUMMY_BOT_ID}:{{TOKEN}}/getMe" in str(json_exc)


def test_response_body_echoing_bot_url_is_redacted():
    async def echo_url_error(request):
        return web.Response(
            status=500,
            text=f"Proxy error for https://api.telegram.org/bot{DUMMY_TOKEN}/getMe",
        )

    async def call_api():
        with pytest.raises(asyncio_helper.ApiHTTPException) as exc_info:
            await asyncio_helper.get_me(DUMMY_TOKEN)
        return str(exc_info.value)

    message = _run_with_local_server(echo_url_error, call_api)
    assert DUMMY_SECRET not in message
    assert f"/bot{DUMMY_BOT_ID}:{{TOKEN}}/getMe" in message
