import asyncio
import os
import pickle

import pytest

from telebot.states import State, StatesGroup
from telebot.storage import StatePickleStorage


def test_state_pickle_storage_accepts_filename_without_directory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    StatePickleStorage(file_path="states.pkl")

    assert os.path.isfile("states.pkl")


def test_async_state_pickle_storage_accepts_filename_without_directory(tmp_path, monkeypatch):
    pytest.importorskip("aiofiles")
    from telebot.asyncio_storage import StatePickleStorage as AsyncStatePickleStorage

    monkeypatch.chdir(tmp_path)
    AsyncStatePickleStorage(file_path="states.pkl")

    assert os.path.isfile("states.pkl")


class MyStates(StatesGroup):
    name = State()


def test_state_pickle_storage_stores_the_name_of_a_state_object(tmp_path):
    storage = StatePickleStorage(file_path=str(tmp_path / "states.pkl"))

    storage.set_state(1, 2, MyStates.name)

    assert storage.get_state(1, 2) == "MyStates:name"


def test_async_state_pickle_storage_stores_the_name_of_a_state_object(tmp_path):
    pytest.importorskip("aiofiles")
    from telebot.asyncio_storage import StatePickleStorage as AsyncStatePickleStorage

    storage = AsyncStatePickleStorage(file_path=str(tmp_path / "states.pkl"))

    async def scenario():
        await storage.set_state(1, 2, MyStates.name)
        return await storage.get_state(1, 2)

    assert asyncio.run(scenario()) == "MyStates:name"


def write_file_of_earlier_version(path, storage):
    # Earlier versions stored the State object itself.
    key = storage._get_key(1, 2, storage.prefix, storage.separator)
    path.write_bytes(pickle.dumps({key: {"state": MyStates.name, "data": {}}}))


def test_state_pickle_storage_reads_a_stored_state_object(tmp_path):
    path = tmp_path / "states.pkl"
    storage = StatePickleStorage(file_path=str(path))
    write_file_of_earlier_version(path, storage)

    assert storage.get_state(1, 2) == "MyStates:name"


def test_async_state_pickle_storage_reads_a_stored_state_object(tmp_path):
    pytest.importorskip("aiofiles")
    from telebot.asyncio_storage import StatePickleStorage as AsyncStatePickleStorage

    path = tmp_path / "states.pkl"
    storage = AsyncStatePickleStorage(file_path=str(path))
    write_file_of_earlier_version(path, storage)

    assert asyncio.run(storage.get_state(1, 2)) == "MyStates:name"


def test_state_pickle_storage_set_data_missing_key_raises_runtime_error(tmp_path):
    storage = StatePickleStorage(file_path=str(tmp_path / "states.pkl"))

    with pytest.raises(RuntimeError, match="does not exist"):
        storage.set_data(1, 2, "foo", "bar")


def test_state_pickle_storage_set_data_existing_key(tmp_path):
    storage = StatePickleStorage(file_path=str(tmp_path / "states.pkl"))
    storage.set_state(1, 2, "active")

    assert storage.set_data(1, 2, "foo", "bar") is True
    assert storage.get_data(1, 2) == {"foo": "bar"}


def test_async_state_pickle_storage_set_data_missing_key_raises_runtime_error(tmp_path):
    pytest.importorskip("aiofiles")
    from telebot.asyncio_storage import StatePickleStorage as AsyncStatePickleStorage

    storage = AsyncStatePickleStorage(file_path=str(tmp_path / "states.pkl"))

    async def scenario():
        with pytest.raises(RuntimeError, match="does not exist"):
            await storage.set_data(1, 2, "foo", "bar")

    asyncio.run(scenario())


def test_async_state_pickle_storage_set_data_existing_key(tmp_path):
    pytest.importorskip("aiofiles")
    from telebot.asyncio_storage import StatePickleStorage as AsyncStatePickleStorage

    storage = AsyncStatePickleStorage(file_path=str(tmp_path / "states.pkl"))

    async def scenario():
        await storage.set_state(1, 2, "active")
        assert await storage.set_data(1, 2, "foo", "bar") is True
        return await storage.get_data(1, 2)

    assert asyncio.run(scenario()) == {"foo": "bar"}


def test_state_pickle_storage_save_missing_key_returns_false(tmp_path):
    storage = StatePickleStorage(file_path=str(tmp_path / "states.pkl"))

    assert storage.save(1, 2, {"foo": "bar"}) is False
    assert storage.get_state(1, 2) is None
    assert storage.get_data(1, 2) == {}


def test_state_pickle_storage_save_existing_key(tmp_path):
    storage = StatePickleStorage(file_path=str(tmp_path / "states.pkl"))
    storage.set_state(1, 2, "active")

    assert storage.save(1, 2, {"foo": "bar"}) is True
    assert storage.get_data(1, 2) == {"foo": "bar"}


def test_state_pickle_storage_deleted_state_in_context_is_not_restored(tmp_path):
    storage = StatePickleStorage(file_path=str(tmp_path / "states.pkl"))
    storage.set_state(1, 2, "active")
    storage.set_data(1, 2, "foo", "bar")

    with storage.get_interactive_data(1, 2) as data:
        data["baz"] = "qux"
        storage.delete_state(1, 2)

    assert storage.get_state(1, 2) is None
    storage.set_state(1, 2, "active")
    assert storage.get_data(1, 2) == {}


def test_async_state_pickle_storage_save_missing_key_returns_false(tmp_path):
    pytest.importorskip("aiofiles")
    from telebot.asyncio_storage import StatePickleStorage as AsyncStatePickleStorage

    storage = AsyncStatePickleStorage(file_path=str(tmp_path / "states.pkl"))

    async def scenario():
        assert await storage.save(1, 2, {"foo": "bar"}) is False
        assert await storage.get_state(1, 2) is None
        assert await storage.get_data(1, 2) == {}

    asyncio.run(scenario())


def test_async_state_pickle_storage_save_existing_key(tmp_path):
    pytest.importorskip("aiofiles")
    from telebot.asyncio_storage import StatePickleStorage as AsyncStatePickleStorage

    storage = AsyncStatePickleStorage(file_path=str(tmp_path / "states.pkl"))

    async def scenario():
        await storage.set_state(1, 2, "active")
        assert await storage.save(1, 2, {"foo": "bar"}) is True
        return await storage.get_data(1, 2)

    assert asyncio.run(scenario()) == {"foo": "bar"}


def test_async_state_pickle_storage_deleted_state_in_context_is_not_restored(tmp_path):
    pytest.importorskip("aiofiles")
    from telebot.asyncio_storage import StatePickleStorage as AsyncStatePickleStorage

    storage = AsyncStatePickleStorage(file_path=str(tmp_path / "states.pkl"))

    async def scenario():
        await storage.set_state(1, 2, "active")
        await storage.set_data(1, 2, "foo", "bar")

        async with storage.get_interactive_data(1, 2) as data:
            data["baz"] = "qux"
            await storage.delete_state(1, 2)

        assert await storage.get_state(1, 2) is None
        await storage.set_state(1, 2, "active")
        return await storage.get_data(1, 2)

    assert asyncio.run(scenario()) == {}
