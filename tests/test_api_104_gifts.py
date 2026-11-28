import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

from telebot import TeleBot, apihelper, asyncio_helper, types
from telebot.async_telebot import AsyncTeleBot


@pytest.mark.parametrize('is_async', [False, True])
def test_get_unique_gift(monkeypatch, is_async):
    sticker = {
        'file_id': 's', 'file_unique_id': 'su', 'type': 'regular',
        'width': 512, 'height': 512, 'is_animated': False, 'is_video': False,
    }
    response = {
        'base_name': 'Gift', 'name': 'Gift-1', 'number': 1, 'gift_id': '42',
        'model': {'name': 'Model', 'sticker': sticker, 'rarity_per_mille': 1000},
        'symbol': {'name': 'Symbol', 'sticker': sticker, 'rarity_per_mille': 1000},
        'backdrop': {
            'name': 'Backdrop', 'rarity_per_mille': 1000,
            'colors': {'center_color': 1, 'edge_color': 2, 'symbol_color': 3, 'text_color': 4},
        },
    }
    if is_async:
        request = AsyncMock(return_value=response)
        monkeypatch.setattr(asyncio_helper, '_process_request', request)
        bot = AsyncTeleBot('1:fake', validate_token=False)
        result = asyncio.run(bot.get_unique_gift('Gift-1'))
    else:
        request = Mock(return_value=response)
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = TeleBot('1:fake', validate_token=False, threaded=False)
        result = bot.get_unique_gift('Gift-1')

    request.assert_called_once_with('1:fake', 'getUniqueGift', params={'name': 'Gift-1'})
    assert isinstance(result, types.UniqueGift)
    assert result.name == 'Gift-1'
    assert result.gift_id == '42'
    assert isinstance(result.model.sticker, types.Sticker)
    assert isinstance(result.backdrop.colors, types.UniqueGiftBackdropColors)


@pytest.mark.parametrize('is_async', [False, True])
def test_delete_business_account_gift(monkeypatch, is_async):
    if is_async:
        request = AsyncMock(return_value=True)
        monkeypatch.setattr(asyncio_helper, '_process_request', request)
        bot = AsyncTeleBot('1:fake', validate_token=False)
        result = asyncio.run(bot.delete_business_account_gift('business-id', 'gift-id'))
    else:
        request = Mock(return_value=True)
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = TeleBot('1:fake', validate_token=False, threaded=False)
        result = bot.delete_business_account_gift('business-id', 'gift-id')

    request.assert_called_once_with(
        '1:fake', 'deleteBusinessAccountGift',
        params={'business_connection_id': 'business-id', 'owned_gift_id': 'gift-id'},
        method='post',
    )
    assert result is True
