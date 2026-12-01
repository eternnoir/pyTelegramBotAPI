import asyncio
from unittest.mock import AsyncMock, Mock

import pytest

from telebot import TeleBot, apihelper, asyncio_filters, asyncio_helper, custom_filters, types
from telebot.async_telebot import AsyncTeleBot
from telebot.asyncio_storage import StateMemoryStorage as AsyncStateMemoryStorage
from telebot.storage import StateMemoryStorage


BOT_FULL_INFO = {
    'id': 1, 'is_bot': True, 'first_name': 'Bot',
    'can_join_groups': False,
    'can_read_all_group_messages': False,
    'supports_guest_queries': False,
    'supports_inline_queries': False,
    'can_connect_to_business': False,
    'has_main_web_app': False,
    'has_topics_enabled': False,
    'allows_users_to_create_topics': False,
    'can_manage_bots': False,
    'supports_join_request_queries': False,
    'needs_inline_query_location': False,
    'has_topic_sidebar': False,
}


@pytest.mark.parametrize('is_async', [False, True])
def test_get_me_bot_full_info(monkeypatch, is_async):
    payload = {
        **BOT_FULL_INFO,
        'username': 'primary_bot',
        'active_usernames': ['primary_bot', 'secondary_bot'],
        'inline_query_placeholder': 'Search',
        'needs_inline_query_location': True,
        'has_topics_enabled': True,
    }
    if is_async:
        request = AsyncMock(return_value=payload)
        monkeypatch.setattr(asyncio_helper, 'get_me', request)
        result = asyncio.run(AsyncTeleBot('1:fake').get_me())
    else:
        request = Mock(return_value=payload)
        monkeypatch.setattr(apihelper, 'get_me', request)
        bot = TeleBot('1:fake', threaded=False)
        result = bot.user
        assert bot.user is result
    request.assert_called_once_with('1:fake')
    assert isinstance(result, types.BotFullInfo)
    assert not isinstance(result, (types.User, types.Dictionaryable, types.JsonSerializable))
    assert result.can_join_groups is False
    assert result.supports_inline_queries is False
    assert result.active_usernames == payload['active_usernames']
    assert result.inline_query_placeholder == 'Search'
    assert result.needs_inline_query_location is True
    assert result.has_topics_enabled is True
    assert result.has_topic_sidebar is False


@pytest.mark.parametrize('enabled', [False, True])
def test_bot_full_info_topic_sidebar(enabled):
    bot = types.BotFullInfo.de_json({
        **BOT_FULL_INFO, 'has_topics_enabled': True, 'has_topic_sidebar': enabled,
    })
    assert bot.has_topic_sidebar is enabled


def test_async_bot_full_info_cache_refresh(monkeypatch):
    request = AsyncMock(return_value={**BOT_FULL_INFO, 'has_topic_sidebar': True})
    monkeypatch.setattr(asyncio_helper, 'get_me', request)
    monkeypatch.setattr(asyncio_helper, 'set_my_settings', AsyncMock(return_value=True))
    bot = AsyncTeleBot('1:fake')
    bot._user = types.BotFullInfo.de_json(BOT_FULL_INFO.copy())

    assert asyncio.run(bot.set_my_settings(has_topic_sidebar=True)) is True
    assert isinstance(bot.user, types.BotFullInfo)
    assert bot.user.has_topic_sidebar is True
    request.assert_awaited_once_with('1:fake')


@pytest.mark.parametrize('field, expected', [
    ({}, None),
    ({'active_usernames': []}, []),
    ({'active_usernames': ['secondary_bot', 'primary_bot']}, ['secondary_bot', 'primary_bot']),
])
def test_bot_full_info_active_usernames(field, expected):
    payload = {**BOT_FULL_INFO, **field}
    bot = types.BotFullInfo.de_json(payload)
    assert bot.active_usernames == expected
    assert not isinstance(bot, (types.Dictionaryable, types.JsonSerializable))


@pytest.mark.parametrize('field, expected', [
    ({}, None),
    ({'inline_query_placeholder': 'Search'}, 'Search'),
])
def test_bot_full_info_placeholder(field, expected):
    payload = {**BOT_FULL_INFO, **field}
    bot = types.BotFullInfo.de_json(payload)
    assert bot.inline_query_placeholder == expected


@pytest.mark.parametrize('field, expected', [
    ({'needs_inline_query_location': False}, False),
    ({'needs_inline_query_location': True}, True),
])
def test_bot_full_info_inline_location(field, expected):
    payload = {**BOT_FULL_INFO, **field}
    bot = types.BotFullInfo.de_json(payload)
    assert bot.needs_inline_query_location is expected


def test_bot_full_info_deprecated_user_members(monkeypatch):
    warning = Mock()
    monkeypatch.setattr(types, 'log_deprecation_warning', warning)
    bot = types.BotFullInfo.de_json(BOT_FULL_INFO.copy())
    assert bot.last_name is None
    assert bot.to_dict() is None
    assert warning.call_count == 2
    assert all('BotFullInfo is a separate class' in call.args[0] for call in warning.call_args_list)
    with pytest.raises(AttributeError):
        bot.unknown_field


def test_user_ignores_deprecated_bot_fields(monkeypatch):
    warning = Mock()
    monkeypatch.setattr(types, 'log_deprecation_warning', warning)
    user = types.User(1, True, 'Bot', can_join_groups=False)
    warning.assert_called_once()
    assert 'can_join_groups' in warning.call_args.args[0]
    assert user.can_join_groups is None
    assert warning.call_count == 2
    assert 'can_join_groups' not in user.to_dict()
    assert '_can_join_groups' not in vars(user)
    warning.reset_mock()
    types.User(1, True, 'Bot', can_join_groups=None)
    warning.assert_not_called()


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
@pytest.mark.parametrize('enabled', [False, True])
def test_set_my_settings_topic_sidebar(monkeypatch, is_async, enabled):
    if is_async:
        request = AsyncMock(return_value=True)
        monkeypatch.setattr(asyncio_helper, '_process_request', request)
        bot = AsyncTeleBot('1:fake', validate_token=False)
        result = asyncio.run(bot.set_my_settings(has_topic_sidebar=enabled))
    else:
        request = Mock(return_value=True)
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = TeleBot('1:fake', validate_token=False, threaded=False)
        result = bot.set_my_settings(has_topic_sidebar=enabled)

    assert result is True
    request.assert_called_once_with(
        '1:fake', 'setMySettings', params={'has_topic_sidebar': enabled}, method='post',
    )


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


@pytest.mark.parametrize('is_async', [False, True])
@pytest.mark.parametrize('date, message_type', [
    (1, types.Message), (0, types.InaccessibleMessage), (None, type(None)),
])
def test_callback_query_modes(monkeypatch, is_async, date, message_type):
    callback = {
        'id': 'query', 'from': {'id': 42, 'is_bot': False, 'first_name': 'User'},
        'chat_instance': 'chat-instance', 'data': 'click',
    }
    if date is None:
        callback['inline_message_id'] = 'inline-id'
    else:
        callback['message'] = {
            'message_id': 10, 'date': date, 'chat': {'id': -100, 'type': 'supergroup'},
        }
    update = types.Update.de_json({'update_id': 1, 'callback_query': callback})
    query = update.callback_query
    assert isinstance(query.message, message_type)
    assert query.inline_message_id == ('inline-id' if date is None else None)
    chat_id = 42 if date is None else -100
    received = []

    if is_async:
        request = AsyncMock(return_value=True)
        monkeypatch.setattr(asyncio_helper, '_process_request', request)
        bot = AsyncTeleBot('1:fake', state_storage=AsyncStateMemoryStorage())
        bot.add_custom_filter(asyncio_filters.StateFilter(bot))

        @bot.callback_query_handler(state='ready')
        async def handler(call):
            received.append(call.id)
            if call.inline_message_id:
                await bot.edit_message_text('Updated', inline_message_id=call.inline_message_id)

        async def run():
            await bot.set_state(42, 'ready', chat_id=chat_id)
            await bot.process_new_updates([update])

        asyncio.run(run())
    else:
        request = Mock(return_value=True)
        monkeypatch.setattr(apihelper, '_make_request', request)
        bot = TeleBot('1:fake', threaded=False, state_storage=StateMemoryStorage())
        bot.add_custom_filter(custom_filters.StateFilter(bot))

        @bot.callback_query_handler(state='ready')
        def handler(call):
            received.append(call.id)
            if call.inline_message_id:
                bot.edit_message_text('Updated', inline_message_id=call.inline_message_id)

        bot.set_state(42, 'ready', chat_id=chat_id)
        bot.process_new_updates([update])

    assert received == ['query']
    if date is None:
        request.assert_called_once()
        assert request.call_args.args[1] == 'editMessageText'
        assert request.call_args.kwargs['params']['inline_message_id'] == 'inline-id'
    else:
        request.assert_not_called()
