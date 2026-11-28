import asyncio
import json

import telebot
from telebot import apihelper, types, util
from telebot.async_telebot import AsyncTeleBot
from telebot.asyncio_handler_backends import BaseMiddleware


def make_update():
    return types.Update.de_json({
        'update_id': 1,
        'widget_query': {
            'id': 'query-id',
            'from': {'id': 2, 'is_bot': False, 'first_name': 'User'},
            'chat': {'id': 3, 'type': 'private'},
            'message_id': 4,
            'chat_instance': 'chat-instance',
            'type': {'type': 'data'},
            'data': 'click',
            'widget_id': 'widget-id',
        },
    })


def test_widget_query_deserialization():
    update = make_update()
    query = update.widget_query
    assert isinstance(query, types.WidgetQuery)
    assert query.id == 'query-id'
    assert query.from_user.id == 2
    assert query.chat.id == 3
    assert query.message_id == 4
    assert query.chat_instance == 'chat-instance'
    assert query.data == 'click'
    assert query.widget_id == 'widget-id'
    assert query.inline_message_id is None
    assert query.type is None  # TODO(1.6): verify WidgetQueryType deserialization
    assert 'widget_query' in util.update_types


def test_widget_query_sync_handler_and_typed_middleware(monkeypatch):
    monkeypatch.setattr(apihelper, 'ENABLE_MIDDLEWARE', True)
    bot = telebot.TeleBot('1:fake', validate_token=False, threaded=False)
    received = []

    @bot.middleware_handler(update_types=['widget_query'])
    def middleware(bot_instance, query):
        received.append(('middleware', query.id))

    @bot.widget_query_handler(func=lambda query: query.data == 'click')
    def handler(query):
        received.append(('handler', query.id))

    bot.process_new_updates([make_update()])
    assert received == [('middleware', 'query-id'), ('handler', 'query-id')]


def test_widget_query_async_handler():
    bot = AsyncTeleBot('1:fake', validate_token=False)
    received = []

    class WidgetMiddleware(BaseMiddleware):
        update_types = ['widget_query']

        async def pre_process(self, query, data):
            received.append(('middleware', query.id))

        async def post_process(self, query, data, exception):
            pass

    bot.setup_middleware(WidgetMiddleware())

    @bot.widget_query_handler(func=lambda query: query.data == 'click')
    async def handler(query):
        received.append(('handler', query.id))

    asyncio.run(bot.process_new_updates([make_update()]))
    assert received == [('middleware', 'query-id'), ('handler', 'query-id')]


def test_update_without_widget_query():
    update = types.Update.de_json({'update_id': 1})
    assert update.widget_query is None


def test_inline_widget_query_deserialization():
    query = types.WidgetQuery.de_json(json.dumps({
        'id': 'inline-query',
        'from': {'id': 2, 'is_bot': False, 'first_name': 'User'},
        'inline_message_id': 'inline-message',
        'chat_instance': 'chat-instance',
        'chat_type': 'group',
        'type': {'type': 'data'},
        'data': 'click',
    }))
    assert query.inline_message_id == 'inline-message'
    assert query.chat_type == 'group'
    assert query.chat is None
    assert query.message_id is None
    assert query.widget_id is None


def test_register_widget_query_handler_sync():
    bot = telebot.TeleBot('1:fake', validate_token=False, threaded=False)
    received = []
    bot.register_widget_query_handler(lambda query: received.append(query.id))
    bot.process_new_updates([make_update()])
    assert received == ['query-id']


def test_register_widget_query_handler_async():
    bot = AsyncTeleBot('1:fake', validate_token=False)
    received = []

    async def handler(query):
        received.append(query.id)

    bot.register_widget_query_handler(handler)
    asyncio.run(bot.process_new_updates([make_update()]))
    assert received == ['query-id']
