import json

import pytest
from requests import Response

from telebot import apihelper


def _json_response(status, body):
    response = Response()
    response.status_code = status
    response.encoding = 'utf-8'
    response._content = json.dumps(body).encode('utf-8')
    return response


@pytest.mark.parametrize('status', [200, 201, 299])
def test_2xx_status_accepts_successful_json(status):
    body = {'ok': True, 'result': True}

    assert apihelper._check_result('deleteMessage', _json_response(status, body)) == body


def test_invalid_json_with_2xx_status_raises_json_error():
    response = _json_response(201, {})
    response._content = b'not JSON'

    with pytest.raises(apihelper.ApiInvalidJSONException):
        apihelper._check_result('deleteMessage', response)


@pytest.mark.parametrize('status', [300, 502])
def test_non_2xx_status_rejects_successful_json(status):
    response = _json_response(status, {'ok': True, 'result': True})

    with pytest.raises(apihelper.ApiHTTPException) as caught:
        apihelper._check_result('deleteMessage', response)

    assert caught.value.result is response


def test_rate_limit_response_preserves_retry_after():
    response = _json_response(429, {
        'ok': False,
        'error_code': 429,
        'description': 'Too Many Requests',
        'parameters': {'retry_after': 15},
    })

    with pytest.raises(apihelper.ApiTelegramException) as caught:
        apihelper._check_result('deleteMessage', response)

    assert caught.value.error_code == 429
    assert caught.value.result_json['parameters']['retry_after'] == 15
