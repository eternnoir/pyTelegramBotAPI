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
