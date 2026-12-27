import asyncio
import json

import pytest

from telebot import TeleBot, apihelper, asyncio_helper, types
from telebot.async_telebot import AsyncTeleBot


@pytest.fixture(params=[False, True], ids=['sync', 'async'])
def send(monkeypatch, request):
    captured = {}

    def request_message(token, method_url, params=None, **kwargs):
        captured.update(params)
        return {'message_id': 1, 'date': 0, 'chat': {'id': 2, 'type': 'private'}}

    async def async_request_message(token, method_url, params=None, **kwargs):
        return request_message(token, method_url, params, **kwargs)

    defaults = {
        'parse_mode': 'HTML', 'disable_notification': True,
        'protect_content': True, 'allow_sending_without_reply': True,
    }
    if request.param:
        monkeypatch.setattr(asyncio_helper, '_process_request', async_request_message)
        bot = AsyncTeleBot('1:fake', validate_token=False, **defaults)
    else:
        monkeypatch.setattr(apihelper, '_make_request', request_message)
        bot = TeleBot('1:fake', validate_token=False, threaded=False, **defaults)

    def call(method_name, **kwargs):
        result = getattr(bot, method_name)(2, **kwargs)
        if request.param:
            asyncio.run(result)
        return captured

    return call


PAID_MEDIA = ('send_paid_media', {'star_count': 1, 'media': [types.InputPaidMediaPhoto('photo-id')]})
LIVE_PHOTO = ('send_live_photo', {'live_photo': 'video-id', 'photo': 'photo-id'})
RICH_MESSAGE = ('send_rich_message', {'rich_message': types.InputRichMessage(html='<b>hello</b>')})


@pytest.mark.parametrize('method_name, arguments', [PAID_MEDIA, LIVE_PHOTO, RICH_MESSAGE])
def test_bot_defaults_are_used(send, method_name, arguments):
    reply_parameters = types.ReplyParameters(5)
    params = send(method_name, reply_parameters=reply_parameters, **arguments)
    assert params['disable_notification'] is True
    assert params['protect_content'] is True
    assert json.loads(params['reply_parameters']) == {'message_id': 5, 'allow_sending_without_reply': True}
    assert reply_parameters.allow_sending_without_reply is None
    if method_name != 'send_rich_message':  # has no parse_mode
        assert params['parse_mode'] == 'HTML'


@pytest.mark.parametrize('method_name, arguments', [PAID_MEDIA, LIVE_PHOTO])
@pytest.mark.parametrize('entities', [[], [types.MessageEntity('bold', 0, 5)]])
def test_caption_entities_prevent_default_parse_mode(send, method_name, arguments, entities):
    params = send(method_name, caption='hello', caption_entities=entities, **arguments)

    assert 'parse_mode' not in params
    assert json.loads(params.get('caption_entities', '[]')) == [entity.to_dict() for entity in entities]


@pytest.mark.parametrize('method_name, arguments', [PAID_MEDIA, LIVE_PHOTO])
def test_arguments_override_bot_defaults(send, method_name, arguments):
    params = send(
        method_name, parse_mode='MarkdownV2', disable_notification=False, protect_content=False,
        reply_parameters=types.ReplyParameters(5, allow_sending_without_reply=False), **arguments,
    )
    assert params['parse_mode'] == 'MarkdownV2'
    assert params['disable_notification'] is False
    assert params['protect_content'] is False
    assert json.loads(params['reply_parameters'])['allow_sending_without_reply'] is False
