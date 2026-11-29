import asyncio
import json
from unittest.mock import AsyncMock, Mock

import pytest

from telebot import TeleBot, apihelper, asyncio_helper, types
from telebot.async_telebot import AsyncTeleBot


@pytest.mark.parametrize('is_async', [False, True])
@pytest.mark.parametrize('method, endpoint, id_field, target', [
    ('verify_user', 'verifyUser', 'user_id', 42),
    ('verify_chat', 'verifyChat', 'chat_id', '@channel'),
])
@pytest.mark.parametrize('formatting', [None, 'HTML', 'entities'])
def test_verify_custom_description(monkeypatch, is_async, method, endpoint, id_field, target, formatting):
    if is_async:
        request = AsyncMock(return_value=True)
        monkeypatch.setattr(asyncio_helper, '_process_request', request)
        bot = AsyncTeleBot('1:fake', validate_token=False)
    else:
        request = Mock(return_value=True)
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = TeleBot('1:fake', validate_token=False, threaded=False)

    description = 'Link'
    options = {}
    expected = {id_field: target, 'custom_description': description}
    if formatting == 'HTML':
        options['custom_description_parse_mode'] = 'HTML'
        expected['custom_description_parse_mode'] = 'HTML'
    elif formatting == 'entities':
        entity = types.MessageEntity('text_link', 0, 4, url='https://example.com')
        options['custom_description_entities'] = [entity]
        expected['custom_description_entities'] = [entity.to_dict()]

    result = getattr(bot, method)(target, description, **options)
    if is_async:
        result = asyncio.run(result)
    assert result is True

    request.assert_called_once()
    assert request.call_args.args == ('1:fake', endpoint)
    assert request.call_args.kwargs['method'] == 'post'
    payload = request.call_args.kwargs['params'].copy()
    if 'custom_description_entities' in payload:
        payload['custom_description_entities'] = json.loads(payload['custom_description_entities'])
    assert payload == expected
