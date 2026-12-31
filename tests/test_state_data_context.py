import asyncio

import pytest

from telebot.asyncio_storage import StateMemoryStorage as AsyncStateMemoryStorage
from telebot.storage import StateMemoryStorage


def test_state_data_context_does_not_suppress_exceptions():
    storage = StateMemoryStorage()
    storage.set_state(1, 2, "active")

    with pytest.raises(KeyError, match="age"):
        with storage.get_interactive_data(1, 2) as data:
            data["name"] = "John"
            data["age"]

    # Changes made before the exception are still saved
    assert storage.get_data(1, 2) == {"name": "John"}


def test_async_state_data_context_does_not_suppress_exceptions():
    storage = AsyncStateMemoryStorage()

    async def scenario():
        await storage.set_state(1, 2, "active")

        with pytest.raises(KeyError, match="age"):
            async with storage.get_interactive_data(1, 2) as data:
                data["name"] = "John"
                data["age"]

        return await storage.get_data(1, 2)

    assert asyncio.run(scenario()) == {"name": "John"}
