import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

from telebot import TeleBot, apihelper, asyncio_helper, types
from telebot.async_telebot import AsyncTeleBot


def test_chat_full_info_emoji_share_theme(chat_full_info_required_fields):
    chat = types.ChatFullInfo.de_json({
        'id': 1, 'type': 'private',
        **chat_full_info_required_fields,
        'share_theme': {
            'type': 'emoji',
            'emojis': [
                {'type': 'emoji', 'emoji': '👍'},
                {'type': 'custom_emoji', 'custom_emoji_id': '42'},
            ],
            'background_backdrop_id': 7,
        },
    })
    assert isinstance(chat.share_theme, types.ChatShareThemeEmoji)
    assert chat.share_theme.type == 'emoji'
    assert chat.share_theme.background_backdrop_id == 7
    emoji, custom_emoji = chat.share_theme.emojis
    assert isinstance(emoji, types.EmojiTypeEmoji)
    assert emoji.type == 'emoji'
    assert emoji.emoji == '👍'
    assert isinstance(custom_emoji, types.EmojiTypeCustomEmoji)
    assert custom_emoji.type == 'custom_emoji'
    assert custom_emoji.custom_emoji_id == '42'


def test_empty_emoji_share_theme():
    theme = types.ChatShareTheme.de_json({'type': 'emoji', 'emojis': []})
    assert theme.emojis == []
    assert theme.background_backdrop_id is None


def test_emoji_type_unknown():
    with pytest.raises(ValueError, match='Unknown type of EmojiType'):
        types.EmojiType.de_json({'type': 'unknown'})


def test_chat_full_info_unique_gift_share_theme(chat_full_info_required_fields):
    sticker = {
        'file_id': 's', 'file_unique_id': 'su', 'type': 'regular',
        'width': 512, 'height': 512, 'is_animated': False, 'is_video': False,
    }
    chat = types.ChatFullInfo.de_json({
        'id': -1001, 'type': 'channel',
        **chat_full_info_required_fields,
        'share_theme': {
            'type': 'unique_gift',
            'gift': {
                'base_name': 'Gift', 'name': 'Gift-1', 'number': 1, 'gift_id': '42',
                'model': {'name': 'Model', 'sticker': sticker, 'rarity_per_mille': 1000},
                'symbol': {'name': 'Symbol', 'sticker': sticker, 'rarity_per_mille': 1000},
                'backdrop': {
                    'name': 'Backdrop', 'rarity_per_mille': 1000,
                    'colors': {'center_color': 1, 'edge_color': 2, 'symbol_color': 3, 'text_color': 4},
                },
            },
        },
    })
    assert isinstance(chat.share_theme, types.ChatShareThemeUniqueGift)
    assert chat.share_theme.type == 'unique_gift'
    assert isinstance(chat.share_theme.gift, types.UniqueGift)
    assert chat.share_theme.gift.name == 'Gift-1'
    assert isinstance(chat.share_theme.gift.model.sticker, types.Sticker)


def test_chat_full_info_default_share_theme(chat_full_info_required_fields):
    chat = types.ChatFullInfo.de_json({'id': -1001, 'type': 'supergroup', **chat_full_info_required_fields})
    assert chat.share_theme is None


def test_chat_share_theme_unknown_type():
    with pytest.raises(ValueError, match='Unknown type of ChatShareTheme'):
        types.ChatShareTheme.de_json({'type': 'unknown'})


@pytest.mark.parametrize('is_async', [False, True])
def test_get_chat_share_theme_backdrops(monkeypatch, is_async):
    response = {'backdrops': [{
        'id': 7, 'name': 'Blue',
        'colors': {'center_color': 1, 'edge_color': 2, 'symbol_color': 3, 'text_color': 4},
    }]}
    if is_async:
        request = AsyncMock(return_value=response)
        monkeypatch.setattr(asyncio_helper, '_process_request', request)
        bot = AsyncTeleBot('1:fake', validate_token=False)
        result = asyncio.run(bot.get_chat_share_theme_backdrops())
    else:
        request = Mock(return_value=response)
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = TeleBot('1:fake', validate_token=False, threaded=False)
        result = bot.get_chat_share_theme_backdrops()

    request.assert_called_once_with('1:fake', 'getChatShareThemeBackdrops')
    assert isinstance(result, types.ChatShareThemeBackdrops)
    backdrop, = result.backdrops
    assert isinstance(backdrop, types.ChatShareThemeBackdrop)
    assert backdrop.id == 7
    assert backdrop.name == 'Blue'
    assert isinstance(backdrop.colors, types.UniqueGiftBackdropColors)
    assert backdrop.colors.center_color == 1
    assert backdrop.colors.edge_color == 2
    assert backdrop.colors.symbol_color == 3
    assert backdrop.colors.text_color == 4
