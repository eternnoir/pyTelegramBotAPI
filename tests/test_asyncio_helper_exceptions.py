import asyncio
import traceback
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import aiohttp
import pytest
from multidict import CIMultiDict, CIMultiDictProxy
from yarl import URL

from telebot import asyncio_helper

TOKEN_SECRET = 'FAKE_TOKEN'
TOKEN = f'123456:{TOKEN_SECRET}'


@pytest.fixture(params=[':', '%3A', '%3a'], ids=['literal', 'encoded-upper', 'encoded-lower'])
def response(monkeypatch, request):
    # A custom API_URL need not put the token after a /bot prefix.
    result = MagicMock()
    result.reason = 'Test HTTP error'
    encoded_token = TOKEN.replace(':', request.param)
    url = URL(f'https://example.invalid/custom/{encoded_token}/getMe', encoded=True)
    result.request_info = aiohttp.RequestInfo(url, 'GET', CIMultiDictProxy(CIMultiDict()), url)
    result.__str__.return_value = str(url)
    result.json = AsyncMock(side_effect=aiohttp.ContentTypeError(
        result.request_info, (), message='Unexpected content type',
    ))
    result.read = AsyncMock()
    result.text = AsyncMock()
    session = MagicMock()
    session.request.return_value.__aenter__.return_value = result
    session.get.return_value.__aenter__.return_value = result
    monkeypatch.setattr(asyncio_helper.session_manager, 'get_session', AsyncMock(return_value=session))
    return result


@pytest.mark.parametrize('status, exception', [
    (502, asyncio_helper.ApiHTTPException),
    (200, asyncio_helper.ApiInvalidJSONException),
    (201, asyncio_helper.ApiInvalidJSONException),
])
def test_invalid_response_redacts_token_in_full_traceback(response, status, exception):
    response.status = status
    with pytest.raises(exception) as caught:
        asyncio.run(asyncio_helper.get_me(TOKEN))

    error = caught.value
    assert TOKEN_SECRET not in str(error)
    assert '/custom/{TOKEN}/getMe' in str(error)
    assert TOKEN_SECRET not in ''.join(traceback.format_exception(error))
    assert error.result is response


def test_download_http_error_redacts_token_without_reading_body(response):
    response.status = 404
    with pytest.raises(asyncio_helper.ApiHTTPException) as caught:
        asyncio.run(asyncio_helper.download_file(TOKEN, 'photos/missing.jpg'))

    assert TOKEN_SECRET not in str(caught.value)
    assert '/custom/{TOKEN}/getMe' in str(caught.value)
    assert TOKEN_SECRET not in ''.join(traceback.format_exception(caught.value))
    response.read.assert_not_called()
    response.text.assert_not_called()


def test_direct_exception_construction_redacts_only_explicit_token():
    url = f'https://api.telegram.org/bot{TOKEN}/getMe'
    result = SimpleNamespace(status=502, reason='Bad Gateway', request_info=url)
    for exception, response in (
        (asyncio_helper.ApiHTTPException, result),
        (asyncio_helper.ApiInvalidJSONException, url),
    ):
        assert url in str(exception('getMe', response))
        redacted = str(exception('getMe', response, token=TOKEN))
        assert TOKEN not in redacted
        assert url.replace(TOKEN, '{TOKEN}') in redacted


def test_response_decoding_propagates_cancellation(response):
    response.status = 200
    response.json.side_effect = asyncio.CancelledError
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(asyncio_helper.get_me(TOKEN))


@pytest.mark.parametrize('status', [200, 201, 299])
def test_2xx_status_accepts_successful_json(response, status):
    response.status = status
    response.json.side_effect = None
    response.json.return_value = {'ok': True, 'result': {}}

    assert asyncio.run(asyncio_helper.get_me(TOKEN)) == {}


@pytest.mark.parametrize('status', [300, 502])
def test_non_2xx_status_rejects_successful_json_and_redacts_token(response, status):
    response.status = status
    response.json.side_effect = None
    response.json.return_value = {'ok': True, 'result': {}}

    with pytest.raises(asyncio_helper.ApiHTTPException) as caught:
        asyncio.run(asyncio_helper.get_me(TOKEN))

    assert caught.value.result is response
    assert '/custom/{TOKEN}/getMe' in str(caught.value)
    assert TOKEN_SECRET not in ''.join(traceback.format_exception(caught.value))


def test_rate_limit_response_preserves_retry_after(response):
    response.status = 429
    response.json.side_effect = None
    response.json.return_value = {
        'ok': False,
        'error_code': 429,
        'description': 'Too Many Requests',
        'parameters': {'retry_after': 15},
    }

    with pytest.raises(asyncio_helper.ApiTelegramException) as caught:
        asyncio.run(asyncio_helper.get_me(TOKEN))

    assert caught.value.error_code == 429
    assert caught.value.result_json['parameters']['retry_after'] == 15
