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

    if request.param:
        monkeypatch.setattr(asyncio_helper, '_process_request', async_request_message)
        bot = AsyncTeleBot('1:fake', validate_token=False)
    else:
        monkeypatch.setattr(apihelper, '_make_request', request_message)
        bot = TeleBot('1:fake', validate_token=False, threaded=False)

    def call(method_name, *args, **kwargs):
        captured.clear()
        result = getattr(bot, method_name)(*args, **kwargs)
        if request.param:
            result = asyncio.run(result)
        assert result.message_id == 1
        return captured

    return call


@pytest.mark.parametrize('method_name, arguments', [
    ('send_message', {'text': 'hello'}),
    ('send_rich_message', {'rich_message': types.InputRichMessage(html='<b>hello</b>')}),
    ('send_animation', {'animation': 'animation-id'}),
    ('send_audio', {'audio': 'audio-id'}),
    ('send_contact', {'phone_number': '123', 'first_name': 'Test'}),
    ('send_document', {'document': 'document-id'}),
    ('send_live_photo', {'live_photo': 'video-id', 'photo': 'photo-id'}),
    ('send_location', {'latitude': 1, 'longitude': 2}),
    ('send_photo', {'photo': 'photo-id'}),
    ('send_sticker', {'sticker': 'sticker-id'}),
    ('send_venue', {'latitude': 1, 'longitude': 2, 'title': 'Title', 'address': 'Address'}),
    ('send_video', {'video': 'video-id'}),
    ('send_video_note', {'data': 'video-note-id'}),
    ('send_voice', {'voice': 'voice-id'}),
])
def test_send_ephemeral_callback_reply(send, method_name, arguments):
    params = send(
        method_name, chat_id=None, **arguments,
        ephemeral_message_parameters=types.EphemeralMessageParameters(
            callback_query_id='query', replace_callback_query_message=False,
        ),
    )
    assert 'chat_id' not in params
    assert json.loads(params['ephemeral_message_parameters']) == {
        'callback_query_id': 'query', 'replace_callback_query_message': False,
    }


@pytest.mark.parametrize('chat_id, arguments, expected', [
    (2, {}, None),
    (2, {'ephemeral_message_parameters': types.EphemeralMessageParameters(3)}, {'receiver_user_id': 3}),
    (2, {'receiver_user_id': 3, 'callback_query_id': 'old'}, {'receiver_user_id': 3, 'callback_query_id': 'old'}),
    (None, {'callback_query_id': 'old'}, {'callback_query_id': 'old'}),
    (2, {
        'receiver_user_id': 3, 'callback_query_id': 'old',
        'ephemeral_message_parameters': types.EphemeralMessageParameters(4, 'new'),
    }, {'receiver_user_id': 4, 'callback_query_id': 'new'}),
])
def test_send_ephemeral_parameter_compatibility(send, chat_id, arguments, expected):
    params = send('send_message', chat_id, text='hello', **arguments)
    if chat_id is None:
        assert 'chat_id' not in params
    else:
        assert params['chat_id'] == str(chat_id)
    if expected is None:
        assert 'ephemeral_message_parameters' not in params
    else:
        assert json.loads(params['ephemeral_message_parameters']) == expected


def test_chat_id_remains_required_as_an_argument(send):
    with pytest.raises(TypeError, match='chat_id'):
        send('send_message', text='hello')


def test_chat_id_none_is_forwarded_without_client_validation(send):
    params = send('send_message', None, 'hello')
    assert 'chat_id' not in params
    assert 'ephemeral_message_parameters' not in params


def test_message_content_remains_required(send):
    with pytest.raises(TypeError, match='text'):
        send('send_message', 2)


def test_send_message_with_existing_positional_arguments(send):
    params = send(
        'send_message', 2, 'hello', 'HTML',
        link_preview_options=types.LinkPreviewOptions(is_disabled=True),
        reply_parameters=types.ReplyParameters(5),
    )
    assert params['chat_id'] == '2'
    assert params['text'] == 'hello'
    assert params['parse_mode'] == 'HTML'
    assert json.loads(params['link_preview_options']) == {'is_disabled': True}
    assert json.loads(params['reply_parameters']) == {'message_id': 5}


def test_send_photo_with_existing_positional_arguments(send):
    params = send('send_photo', 2, 'photo-id', 'caption', 'HTML')
    assert params['chat_id'] == 2
    assert params['photo'] == 'photo-id'
    assert params['caption'] == 'caption'
    assert params['parse_mode'] == 'HTML'
