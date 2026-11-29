import asyncio

import pytest

import telebot
from telebot import apihelper, asyncio_helper
from telebot.async_telebot import AsyncTeleBot


@pytest.mark.parametrize('is_async', [False, True])
@pytest.mark.parametrize('kwargs,expected', [
    ({'chat_id': 42, 'message_id': 7, 'public_data': '', 'chat_data': ''},
     {'chat_id': 42, 'message_id': 7, 'public_data': '', 'chat_data': ''}),
    ({'inline_message_id': 'inline-id', 'public_data': 'public'},
     {'inline_message_id': 'inline-id', 'public_data': 'public'}),
    ({'chat_id': '@chat', 'message_id': 7, 'chat_data': 'private'},
     {'chat_id': '@chat', 'message_id': 7, 'chat_data': 'private'}),
])
def test_edit_message_widget_data_payload(monkeypatch, is_async, kwargs, expected):
    captured = {}

    def request(token, method_url, params=None, method=None, **unused):
        captured.update(token=token, method_url=method_url, params=params, method=method)
        return True

    async def async_request(token, method_url, params=None, method=None, **unused):
        return request(token, method_url, params, method, **unused)

    if is_async:
        monkeypatch.setattr(asyncio_helper, '_process_request', async_request)
        bot = AsyncTeleBot('1:fake', validate_token=False)
        result = asyncio.run(bot.edit_message_widget_data(**kwargs))
    else:
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = telebot.TeleBot('1:fake', validate_token=False, threaded=False)
        result = bot.edit_message_widget_data(**kwargs)

    assert captured == {'token': '1:fake', 'method_url': 'editMessageWidgetData',
                        'params': expected, 'method': 'post'}
    assert result is True
