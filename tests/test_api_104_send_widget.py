import asyncio
import json

import pytest

import telebot
from telebot import apihelper, asyncio_helper, types, util
from telebot.async_telebot import AsyncTeleBot


@pytest.mark.parametrize('is_async', [False, True])
def test_widget_message_matches_media_handler(is_async):
    update = types.Update.de_json({
        'update_id': 1,
        'message': {'message_id': 2, 'date': 1, 'chat': {'id': 42, 'type': 'private'},
                    'widget': {'html': '<b>Hi</b>'}},
    })
    received = []
    if is_async:
        bot = AsyncTeleBot('1:fake', validate_token=False)

        @bot.message_handler(content_types=util.content_type_media)
        async def handler(message):
            received.append(message.widget.html)

        asyncio.run(bot.process_new_updates([update]))
    else:
        bot = telebot.TeleBot('1:fake', validate_token=False, threaded=False)

        @bot.message_handler(content_types=util.content_type_media)
        def handler(message):
            received.append(message.widget.html)

        bot.process_new_updates([update])

    assert received == ['<b>Hi</b>']


@pytest.mark.parametrize('is_async', [False, True])
def test_send_widget_payload_and_message(monkeypatch, is_async):
    captured = {}
    result = {'message_id': 1, 'date': 1, 'chat': {'id': 42, 'type': 'private'},
              'widget': {'html': '<b>Hi</b>'}}

    def request(token, method_url, params=None, method=None, **kwargs):
        captured.update(token=token, method_url=method_url, params=params, method=method)
        return result

    async def async_request(token, method_url, params=None, method=None, **kwargs):
        return request(token, method_url, params, method, **kwargs)

    entity = types.MessageEntity('bold', 0, 2)
    reply = types.ReplyParameters(message_id=9)
    markup = types.InlineKeyboardMarkup()
    markup.add(types.InlineKeyboardButton('Open', callback_data='open'))
    kwargs = dict(message_thread_id=7, width=200, height=50, public_data='', chat_data='',
                  caption='Hi', parse_mode='HTML', caption_entities=[entity],
                  show_caption_above_media=False, allow_queries=False, is_shared=False,
                  disable_notification=False, protect_content=False, allow_paid_broadcast=False,
                  message_effect_id='effect', reply_parameters=reply, reply_markup=markup)
    if is_async:
        monkeypatch.setattr(asyncio_helper, '_process_request', async_request)
        bot = AsyncTeleBot('1:fake', validate_token=False)
        message = asyncio.run(bot.send_widget(42, '<b>Hi</b>', **kwargs))
    else:
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = telebot.TeleBot('1:fake', validate_token=False, threaded=False)
        message = bot.send_widget(42, '<b>Hi</b>', **kwargs)

    assert captured['method_url'] == 'sendWidget'
    assert captured['method'] == 'post'
    payload = captured['params']
    assert payload['chat_id'] == 42
    assert payload['html'] == '<b>Hi</b>'
    for field in ('show_caption_above_media', 'allow_queries', 'is_shared', 'disable_notification',
                  'protect_content', 'allow_paid_broadcast'):
        assert payload[field] is False
    assert payload['public_data'] == payload['chat_data'] == ''
    assert payload['message_thread_id'] == 7
    assert (payload['width'], payload['height']) == (200, 50)
    assert payload['caption'] == 'Hi'
    assert payload['parse_mode'] == 'HTML'
    serialized_entity = json.loads(payload['caption_entities'])[0]
    assert (serialized_entity['type'], serialized_entity['offset'], serialized_entity['length']) == ('bold', 0, 2)
    assert json.loads(payload['reply_parameters'])['message_id'] == 9
    assert json.loads(payload['reply_markup'])['inline_keyboard'][0][0]['callback_data'] == 'open'
    assert payload['message_effect_id'] == 'effect'
    assert isinstance(message, types.Message)
    assert message.content_type == 'widget'
    assert message.widget.html == '<b>Hi</b>'


@pytest.mark.parametrize('is_async', [False, True])
def test_send_widget_omits_unspecified_fields(monkeypatch, is_async):
    captured = {}

    def request(token, method_url, params=None, method=None, **kwargs):
        captured.update(params=params, method_url=method_url)
        return {'message_id': 1, 'date': 1, 'chat': {'id': 42, 'type': 'private'}}

    async def async_request(token, method_url, params=None, method=None, **kwargs):
        return request(token, method_url, params, method, **kwargs)

    if is_async:
        monkeypatch.setattr(asyncio_helper, '_process_request', async_request)
        asyncio.run(AsyncTeleBot('1:fake', validate_token=False).send_widget(42, 'html'))
    else:
        monkeypatch.setattr(apihelper, '_make_request', request)
        telebot.TeleBot('1:fake', validate_token=False, threaded=False).send_widget(42, 'html')
    assert captured['params'] == {'chat_id': 42, 'html': 'html'}


@pytest.mark.parametrize('is_async', [False, True])
def test_send_widget_uses_bot_defaults(monkeypatch, is_async):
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
        asyncio.run(bot.send_widget(42, 'html', disable_notification=False))
    else:
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = telebot.TeleBot('1:fake', validate_token=False, threaded=False, parse_mode='HTML',
                              disable_notification=True, protect_content=True)
        bot.send_widget(42, 'html', disable_notification=False)

    assert captured['parse_mode'] == 'HTML'
    assert captured['protect_content'] is True
    assert captured['disable_notification'] is False
