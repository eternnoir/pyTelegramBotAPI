import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

from telebot import TeleBot, apihelper, asyncio_helper
from telebot.async_telebot import AsyncTeleBot


ALL_SETTINGS = {
    'supports_inline_queries': True,
    'inline_query_placeholder': 'Search',
    'needs_inline_query_location': True,
    'inline_feedback_share_denominator': 100,
    'can_join_groups': True,
    'can_read_all_group_messages': True,
    'can_connect_to_business': True,
    'can_manage_bots': True,
    'supports_guest_queries': True,
    'supports_join_request_queries': True,
    'has_topics_enabled': True,
    'allows_users_to_create_topics': True,
    'has_topic_sidebar': True,
    'can_communicate_with_bots': True,
    'callback_query_mode': 'auto',
}


@pytest.mark.parametrize('is_async', [False, True])
@pytest.mark.parametrize('settings, expected', [
    ({}, {}),
    ({
        'supports_inline_queries': False, 'inline_query_placeholder': '',
        'inline_feedback_share_denominator': 0, 'can_join_groups': None,
    }, {
        'supports_inline_queries': False, 'inline_query_placeholder': '',
        'inline_feedback_share_denominator': 0,
    }),
    (ALL_SETTINGS, ALL_SETTINGS),
])
def test_set_my_settings_payload(monkeypatch, is_async, settings, expected):
    if is_async:
        request = AsyncMock(return_value=True)
        monkeypatch.setattr(asyncio_helper, '_process_request', request)
        bot = AsyncTeleBot('1:fake', validate_token=False)
        result = asyncio.run(bot.set_my_settings(**settings))
    else:
        request = Mock(return_value=True)
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = TeleBot('1:fake', validate_token=False, threaded=False)
        result = bot.set_my_settings(**settings)

    request.assert_called_once_with('1:fake', 'setMySettings', params=expected, method='post')
    assert result is True


@pytest.mark.parametrize('is_async', [False, True])
@pytest.mark.parametrize('success', [False, True])
def test_set_my_settings_refreshes_cached_user_on_success(monkeypatch, is_async, success):
    cached_user = object()
    if is_async:
        monkeypatch.setattr(asyncio_helper, 'set_my_settings', AsyncMock(return_value=success))
        bot = AsyncTeleBot('1:fake', validate_token=False)
        bot._user = cached_user
        fresh_user = object()
        get_me = AsyncMock(return_value=fresh_user)
        monkeypatch.setattr(bot, 'get_me', get_me)
        assert asyncio.run(bot.set_my_settings()) is success
        assert bot.user is (fresh_user if success else cached_user)
        if success:
            get_me.assert_awaited_once_with()
        else:
            get_me.assert_not_awaited()
    else:
        monkeypatch.setattr(apihelper, 'set_my_settings', Mock(return_value=success))
        bot = TeleBot('1:fake', validate_token=False, threaded=False)
        bot._user = cached_user
        fresh_user = object()
        get_me = Mock(return_value=fresh_user)
        monkeypatch.setattr(bot, 'get_me', get_me)
        assert bot.set_my_settings() is success
        assert bot.user is (fresh_user if success else cached_user)
        if success:
            get_me.assert_called_once_with()
        else:
            get_me.assert_not_called()
