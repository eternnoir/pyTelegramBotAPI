import asyncio
import json

import pytest

from telebot import TeleBot, apihelper, asyncio_helper
from telebot.async_telebot import AsyncTeleBot


@pytest.mark.parametrize('batch', [False, True])
@pytest.mark.parametrize('is_async', [False, True])
def test_copy_message_payload_and_widget_restriction(monkeypatch, is_async, batch):
    captured = {}
    message = {'message_id': 42}

    def request(token, method_url, params=None, **kwargs):
        captured.update(method_url=method_url, params=params)
        return [message] if batch else message

    async def async_request(token, method_url, params=None, **kwargs):
        return request(token, method_url, params, **kwargs)

    if is_async:
        monkeypatch.setattr(asyncio_helper, '_process_request', async_request)
        bot = AsyncTeleBot('1:fake', validate_token=False)
    else:
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = TeleBot('1:fake', validate_token=False, threaded=False)

    if batch:
        method = bot.copy_messages
        result = method(1, 2, [3, 4], remove_caption=False)
        expected = {'message_ids': [3, 4], 'remove_caption': False}
    else:
        method = bot.copy_message
        result = method(1, 2, 3, caption='')
        expected = {'message_id': 3, 'caption': ''}

    if is_async:
        result = asyncio.run(result)

    if batch:
        captured['params']['message_ids'] = json.loads(captured['params']['message_ids'])

    assert captured == {
        'method_url': 'copyMessages' if batch else 'copyMessage',
        'params': {'chat_id': 1, 'from_chat_id': 2, **expected},
    }
    assert (result[0] if batch else result).message_id == 42
    assert "widget messages can't be copied" in ' '.join(method.__doc__.split())
    assert ('they are skipped' in method.__doc__) == batch
