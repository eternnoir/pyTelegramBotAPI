import asyncio

import pytest

from telebot import TeleBot, asyncio_filters, custom_filters, types
from telebot.async_telebot import AsyncTeleBot
from telebot.asyncio_storage import StateMemoryStorage as AsyncStateMemoryStorage
from telebot.states.asyncio.context import StateContext as AsyncStateContext
from telebot.states.sync.context import StateContext
from telebot.storage import StateMemoryStorage


@pytest.fixture(params=['ordinary', 'inline', 'shared'])
def widget_update(request):
    query = {
        'id': 'query-id', 'from': {'id': 42, 'is_bot': False, 'first_name': 'User'},
        'type': {'type': 'data'}, 'data': 'click',
    }
    if request.param == 'shared':
        query['widget_id'] = 'shared-id'
        return types.Update.de_json({'update_id': 1, 'shared_widget_query': query}), 'shared_widget_query', 42

    query['chat_instance'] = 'chat-instance'
    if request.param == 'inline':
        query['inline_message_id'] = 'inline-id'
        return types.Update.de_json({'update_id': 1, 'widget_query': query}), 'widget_query', 42

    query['chat'] = {'id': -100, 'type': 'supergroup'}
    query['message_id'] = 10
    return types.Update.de_json({'update_id': 1, 'widget_query': query}), 'widget_query', -100


def test_widget_query_state_sync(widget_update):
    update, update_type, chat_id = widget_update
    bot = TeleBot('1:fake', threaded=False, state_storage=StateMemoryStorage())
    bot.add_custom_filter(custom_filters.StateFilter(bot))
    received = []

    @getattr(bot, f'{update_type}_handler')(state='ready')
    def handler(query):
        received.append(query.id)

    context = StateContext(getattr(update, update_type), bot)
    assert context.set('ready')
    assert context.get() == 'ready'
    assert bot.get_state(42, chat_id) == 'ready'
    bot.process_new_updates([update])
    assert received == ['query-id']


def test_widget_query_state_async(widget_update):
    update, update_type, chat_id = widget_update
    bot = AsyncTeleBot('1:fake', state_storage=AsyncStateMemoryStorage())
    bot.add_custom_filter(asyncio_filters.StateFilter(bot))
    received = []

    @getattr(bot, f'{update_type}_handler')(state='ready')
    async def handler(query):
        received.append(query.id)

    async def run():
        context = AsyncStateContext(getattr(update, update_type), bot)
        assert await context.set('ready')
        assert await context.get() == 'ready'
        assert await bot.get_state(42, chat_id) == 'ready'
        await bot.process_new_updates([update])
        assert received == ['query-id']

    asyncio.run(run())
