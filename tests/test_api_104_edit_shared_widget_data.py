import asyncio

import pytest

import telebot
from telebot import apihelper, asyncio_helper
from telebot.async_telebot import AsyncTeleBot


@pytest.mark.parametrize('is_async', [False, True])
@pytest.mark.parametrize('public_data,cache_time,expected', [
    ('', None, {'widget_id': 'widget-id', 'public_data': ''}),
    ('new data', 5, {'widget_id': 'widget-id', 'public_data': 'new data', 'cache_time': 5}),
    ('new data', 3600, {'widget_id': 'widget-id', 'public_data': 'new data', 'cache_time': 3600}),
])
def test_edit_shared_widget_data_payload(monkeypatch, is_async, public_data, cache_time, expected):
    captured = {}

    def request(token, method_url, params=None, method=None, **kwargs):
        captured.update(token=token, method_url=method_url, params=params, method=method)
        return True

    async def async_request(token, method_url, params=None, method=None, **kwargs):
        return request(token, method_url, params, method, **kwargs)

    if is_async:
        monkeypatch.setattr(asyncio_helper, '_process_request', async_request)
        bot = AsyncTeleBot('1:fake', validate_token=False)
        result = asyncio.run(bot.edit_shared_widget_data('widget-id', public_data, cache_time=cache_time))
    else:
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = telebot.TeleBot('1:fake', validate_token=False, threaded=False)
        result = bot.edit_shared_widget_data('widget-id', public_data, cache_time=cache_time)

    assert captured == {'token': '1:fake', 'method_url': 'editSharedWidgetData',
                        'params': expected, 'method': 'post'}
    assert result is True
