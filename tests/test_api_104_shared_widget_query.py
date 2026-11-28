import asyncio

import telebot
from telebot import apihelper, types, util
from telebot.async_telebot import AsyncTeleBot
from telebot.asyncio_handler_backends import BaseMiddleware


def make_update():
    return types.Update.de_json({
        'update_id': 1,
        'shared_widget_query': {
            'id': 'shared-query-id',
            'from': {'id': 2, 'is_bot': False, 'first_name': 'User'},
            'type': {'type': 'data'},
            'data': 'click',
            'widget_id': 'shared-id',
        },
    })


def test_shared_widget_query_deserialization():
    update = make_update()
    query = update.shared_widget_query
    assert isinstance(query, types.SharedWidgetQuery)
    assert query.id == 'shared-query-id'
    assert query.from_user.id == 2
    assert query.data == 'click'
    assert query.widget_id == 'shared-id'
    assert query.type is None  # TODO(1.6): verify WidgetQueryType deserialization
    assert update.widget_query is None
    assert 'shared_widget_query' in util.update_types
    assert types.Update.de_json({'update_id': 2}).shared_widget_query is None


def test_shared_widget_query_sync_handler_and_typed_middleware(monkeypatch):
    monkeypatch.setattr(apihelper, 'ENABLE_MIDDLEWARE', True)
    bot = telebot.TeleBot('1:fake', validate_token=False, threaded=False)
    received = []

    @bot.middleware_handler(update_types=['shared_widget_query'])
    def middleware(bot_instance, query):
        received.append(('middleware', query.id))

    @bot.widget_query_handler()
    def ordinary_handler(query):
        received.append(('ordinary', query.id))

    @bot.shared_widget_query_handler(func=lambda query: query.data == 'click')
    def shared_handler(query):
        received.append(('shared', query.id))

    bot.process_new_updates([make_update()])
    assert received == [('middleware', 'shared-query-id'), ('shared', 'shared-query-id')]


def test_shared_widget_query_async_handler_and_middleware():
    bot = AsyncTeleBot('1:fake', validate_token=False)
    received = []

    class SharedWidgetMiddleware(BaseMiddleware):
        update_types = ['shared_widget_query']

        async def pre_process(self, query, data):
            received.append(('middleware', query.id))

        async def post_process(self, query, data, exception):
            pass

    bot.setup_middleware(SharedWidgetMiddleware())

    @bot.widget_query_handler()
    async def ordinary_handler(query):
        received.append(('ordinary', query.id))

    @bot.shared_widget_query_handler(func=lambda query: query.data == 'click')
    async def shared_handler(query):
        received.append(('shared', query.id))

    asyncio.run(bot.process_new_updates([make_update()]))
    assert received == [('middleware', 'shared-query-id'), ('shared', 'shared-query-id')]


def test_register_shared_widget_query_handlers():
    sync_bot = telebot.TeleBot('1:fake', validate_token=False, threaded=False)
    async_bot = AsyncTeleBot('1:fake', validate_token=False)
    received = []

    def sync_handler(query):
        received.append(('sync', query.id))

    async def async_handler(query):
        received.append(('async', query.id))

    sync_bot.register_shared_widget_query_handler(sync_handler)
    async_bot.register_shared_widget_query_handler(async_handler)
    sync_bot.process_new_updates([make_update()])
    asyncio.run(async_bot.process_new_updates([make_update()]))
    assert received == [('sync', 'shared-query-id'), ('async', 'shared-query-id')]
