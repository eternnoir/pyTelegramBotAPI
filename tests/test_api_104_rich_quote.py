import asyncio
import json
from unittest.mock import AsyncMock, Mock

import pytest

from telebot import TeleBot, apihelper, asyncio_helper, types
from telebot.async_telebot import AsyncTeleBot


def test_reply_parameters_rich_quote_round_trip():
    payload = {
        'message_id': 12,
        'quote_rich_texts': ['plain', [{'type': 'bold', 'text': 'bold'}]],
        'quote_position': 0,
    }
    parameters = types.ReplyParameters.de_json(payload.copy())
    assert isinstance(parameters.quote_rich_texts[1][0], types.RichTextBold)
    assert parameters.to_dict() == payload
    assert types.ReplyParameters(12).to_dict() == {'message_id': 12}


@pytest.mark.parametrize('is_async', [False, True])
def test_send_message_with_rich_quote(monkeypatch, is_async):
    response = {'message_id': 1, 'date': 0, 'chat': {'id': 2, 'type': 'private'}}
    parameters = types.ReplyParameters(
        12, quote='legacy quote', quote_rich_texts=[types.RichTextBold('bold')], quote_position=3,
    )
    if is_async:
        request = AsyncMock(return_value=response)
        monkeypatch.setattr(asyncio_helper, '_process_request', request)
        bot = AsyncTeleBot('1:fake', validate_token=False)
        asyncio.run(bot.send_message(2, 'hello', reply_parameters=parameters))
    else:
        request = Mock(return_value=response)
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = TeleBot('1:fake', validate_token=False, threaded=False)
        bot.send_message(2, 'hello', reply_parameters=parameters)

    request.assert_called_once()
    assert json.loads(request.call_args.kwargs['params']['reply_parameters']) == {
        'message_id': 12,
        'quote': 'legacy quote',
        'quote_rich_texts': [{'type': 'bold', 'text': 'bold'}],
        'quote_position': 3,
    }
