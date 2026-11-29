import asyncio

import pytest

import telebot
from telebot import apihelper, asyncio_helper
from telebot.async_telebot import AsyncTeleBot


@pytest.mark.parametrize('is_async', [False, True])
@pytest.mark.parametrize('data,expected', [
    (None, {'widget_query_id': 'query-id'}),
    ('', {'widget_query_id': 'query-id', 'data': ''}),
    ('response', {'widget_query_id': 'query-id', 'data': 'response'}),
])
def test_answer_widget_query_payload(monkeypatch, is_async, data, expected):
    captured = {}

    def request(token, method_url, params=None, method=None, **kwargs):
        captured.update(token=token, method_url=method_url, params=params, method=method)
        return True

    async def async_request(token, method_url, params=None, method=None, **kwargs):
        return request(token, method_url, params, method, **kwargs)

    if is_async:
        monkeypatch.setattr(asyncio_helper, '_process_request', async_request)
        bot = AsyncTeleBot('1:fake', validate_token=False)
        result = asyncio.run(bot.answer_widget_query('query-id', data=data))
    else:
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = telebot.TeleBot('1:fake', validate_token=False, threaded=False)
        result = bot.answer_widget_query('query-id', data=data)

    assert captured == {'token': '1:fake', 'method_url': 'answerWidgetQuery', 'params': expected, 'method': 'post'}
    assert result is True
