import inspect

import pytest
from requests import Response

from telebot import TeleBot, apihelper, asyncio_helper, types
from telebot.async_telebot import AsyncTeleBot


@pytest.mark.parametrize('message_thread_id', [None, 42])
@pytest.mark.parametrize('is_async', [False, True])
def test_send_paid_media_passes_optional_message_thread_id(monkeypatch, is_async, message_thread_id):
    captured = {}

    def request(token, method_url, params=None, **kwargs):
        captured.update(method_url=method_url, params=params)
        return {'message_id': 1, 'date': 1, 'chat': {'id': 2, 'type': 'supergroup'}}

    async def async_request(token, method_url, params=None, **kwargs):
        return request(token, method_url, params, **kwargs)

    if is_async:
        monkeypatch.setattr(asyncio_helper, '_process_request', async_request)
        bot = AsyncTeleBot('1:fake', validate_token=False)
    else:
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = TeleBot('1:fake', validate_token=False, threaded=False)

    result = bot.send_paid_media(2, 1, [types.InputPaidMediaPhoto('file')], message_thread_id=message_thread_id)
    if is_async:
        # The mocked transport returns without waiting for any external work.
        with pytest.raises(StopIteration) as completed:
            result.send(None)
        result = completed.value.value

    assert result.message_id == 1
    assert captured['method_url'] == 'sendPaidMedia'
    assert ('message_thread_id' in captured['params']) == (message_thread_id is not None)
    assert captured['params'].get('message_thread_id') == message_thread_id


def test_sync_copy_messages_does_not_accept_show_caption_above_media():
    assert 'show_caption_above_media' not in inspect.signature(apihelper.copy_messages).parameters


@pytest.mark.parametrize('poll_timeout', [None, 0, 7])
def test_sync_get_updates_preserves_poll_timeout(monkeypatch, poll_timeout):
    captured = {}

    def request(method, url, **kwargs):
        captured.update(kwargs)
        response = Response()
        response.status_code = 200
        response._content = b'{"ok": true, "result": []}'
        return response

    monkeypatch.setattr(apihelper, 'CUSTOM_REQUEST_SENDER', request)
    bot = TeleBot('1:fake', validate_token=False, threaded=False)

    assert bot.get_updates(timeout=20, long_polling_timeout=poll_timeout) == []
    expected_params = None if poll_timeout is None else {'timeout': poll_timeout}
    assert captured['params'] == expected_params
    assert captured['timeout'] == (20, 20)


@pytest.mark.parametrize('poll_timeout', [None, 0, 7])
def test_async_get_updates_preserves_poll_timeout(monkeypatch, poll_timeout):
    captured = {}

    async def request(token, method_url, params=None, request_timeout=None):
        captured.update(params=params, request_timeout=request_timeout)
        return []

    monkeypatch.setattr(asyncio_helper, '_process_request', request)
    bot = AsyncTeleBot('1:fake', validate_token=False)

    with pytest.raises(StopIteration) as completed:
        bot.get_updates(timeout=poll_timeout, request_timeout=20).send(None)

    assert completed.value.value == []
    assert captured['params'] == ({} if poll_timeout is None else {'timeout': poll_timeout})
    assert captured['request_timeout'] == 20


@pytest.mark.parametrize('is_async', [False, True])
@pytest.mark.parametrize('value', [None, ''])
@pytest.mark.parametrize(('method', 'endpoint', 'field', 'args'), [
    ('send_message_draft', 'sendMessageDraft', 'text', {'chat_id': 1, 'draft_id': 2}),
    ('edit_message_caption', 'editMessageCaption', 'caption', {'chat_id': 1, 'message_id': 2}),
])
def test_optional_message_content(monkeypatch, is_async, value, method, endpoint, field, args):
    captured = {}

    def request(token, method_url, params=None, **kwargs):
        captured.update(method_url=method_url, params=params)
        return True

    async def async_request(token, method_url, params=None, **kwargs):
        return request(token, method_url, params, **kwargs)

    if is_async:
        monkeypatch.setattr(asyncio_helper, '_process_request', async_request)
        bot = AsyncTeleBot('1:fake', validate_token=False)
    else:
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = TeleBot('1:fake', validate_token=False, threaded=False)

    options = {} if value is None else {field: value}
    result = getattr(bot, method)(**args, **options)
    if is_async:
        with pytest.raises(StopIteration) as completed:
            result.send(None)
        result = completed.value.value

    assert result is True
    assert captured == {'method_url': endpoint, 'params': {**args, **options}}
