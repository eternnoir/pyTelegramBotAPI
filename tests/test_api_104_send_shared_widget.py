import asyncio
import json

import pytest

import telebot
from telebot import apihelper, asyncio_helper, types
from telebot.async_telebot import AsyncTeleBot


@pytest.mark.parametrize('is_async', [False, True])
def test_send_shared_widget_payload_and_message(monkeypatch, is_async):
    captured = {}
    result = {'message_id': 1, 'date': 1, 'chat': {'id': 42, 'type': 'private'},
              'widget': {'id': 'shared-id', 'html': '<b>Hi</b>'}}

    def request(token, method_url, params=None, method=None, **kwargs):
        captured.update(token=token, method_url=method_url, params=params, method=method)
        return result

    async def async_request(token, method_url, params=None, method=None, **kwargs):
        return request(token, method_url, params, method, **kwargs)

    reply = types.ReplyParameters(message_id=9)
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton('Open', callback_data='open'))
    kwargs = dict(message_thread_id=7, chat_data='', caption='Hi', parse_mode='HTML',
                  caption_entities=[types.MessageEntity('bold', 0, 2)], show_caption_above_media=False,
                  disable_notification=False, protect_content=False, allow_paid_broadcast=False,
                  message_effect_id='effect', reply_parameters=reply, reply_markup=markup)
    if is_async:
        monkeypatch.setattr(asyncio_helper, '_process_request', async_request)
        bot = AsyncTeleBot('1:fake', validate_token=False)
        message = asyncio.run(bot.send_shared_widget(42, 'shared-id', **kwargs))
    else:
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = telebot.TeleBot('1:fake', validate_token=False, threaded=False)
        message = bot.send_shared_widget(42, 'shared-id', **kwargs)

    assert captured['method_url'] == 'sendSharedWidget'
    assert captured['method'] == 'post'
    payload = captured['params']
    assert payload['chat_id'] == 42
    assert payload['widget_id'] == 'shared-id'
    assert payload['message_thread_id'] == 7
    assert payload['chat_data'] == ''
    assert payload['caption'] == 'Hi'
    assert payload['parse_mode'] == 'HTML'
    entity = json.loads(payload['caption_entities'])[0]
    assert (entity['type'], entity['offset'], entity['length']) == ('bold', 0, 2)
    for field in ('show_caption_above_media', 'disable_notification', 'protect_content', 'allow_paid_broadcast'):
        assert payload[field] is False
    assert payload['message_effect_id'] == 'effect'
    assert json.loads(payload['reply_parameters'])['message_id'] == 9
    assert json.loads(payload['reply_markup'])['inline_keyboard'][0][0]['callback_data'] == 'open'
    assert isinstance(message, types.Message)
    assert message.widget.id == 'shared-id'


@pytest.mark.parametrize('is_async', [False, True])
def test_send_shared_widget_omits_unspecified_fields(monkeypatch, is_async):
    captured = {}

    def request(token, method_url, params=None, method=None, **kwargs):
        captured.update(params=params)
        return {'message_id': 1, 'date': 1, 'chat': {'id': 42, 'type': 'private'}}

    async def async_request(token, method_url, params=None, method=None, **kwargs):
        return request(token, method_url, params, method, **kwargs)

    if is_async:
        monkeypatch.setattr(asyncio_helper, '_process_request', async_request)
        asyncio.run(AsyncTeleBot('1:fake', validate_token=False).send_shared_widget(42, 'shared-id'))
    else:
        monkeypatch.setattr(apihelper, '_make_request', request)
        telebot.TeleBot('1:fake', validate_token=False, threaded=False).send_shared_widget(42, 'shared-id')
    assert captured['params'] == {'chat_id': 42, 'widget_id': 'shared-id'}


@pytest.mark.parametrize('is_async', [False, True])
def test_send_shared_widget_uses_bot_defaults(monkeypatch, is_async):
    captured = {}

    def request(token, method_url, params=None, method=None, **kwargs):
        captured.update(params)
        return {'message_id': 1, 'date': 1, 'chat': {'id': 42, 'type': 'private'}}

    async def async_request(token, method_url, params=None, method=None, **kwargs):
        return request(token, method_url, params, method, **kwargs)

    if is_async:
        monkeypatch.setattr(asyncio_helper, '_process_request', async_request)
        bot = AsyncTeleBot('1:fake', validate_token=False, parse_mode='HTML',
                           disable_notification=True, protect_content=True)
        asyncio.run(bot.send_shared_widget(42, 'shared-id', disable_notification=False))
    else:
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = telebot.TeleBot('1:fake', validate_token=False, threaded=False, parse_mode='HTML',
                              disable_notification=True, protect_content=True)
        bot.send_shared_widget(42, 'shared-id', disable_notification=False)

    assert captured['parse_mode'] == 'HTML'
    assert captured['protect_content'] is True
    assert captured['disable_notification'] is False
