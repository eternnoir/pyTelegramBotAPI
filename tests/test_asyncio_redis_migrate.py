import asyncio
import inspect
import json

from telebot.asyncio_storage.redis_storage import StateRedisStorage


class FakeAsyncRedis:
    def __init__(self, initial_keys):
        self.store = dict(initial_keys)
        self.hashes = {}
        self.deleted = []

    async def keys(self, pattern):
        prefix = pattern.rstrip("*")
        return [
            key.encode("utf-8") if isinstance(key, str) else key
            for key in self.store
            if key.startswith(prefix)
        ]

    async def get(self, key):
        return self.store.get(key)

    async def hset(self, name, key, value):
        self.hashes.setdefault(name, {})[key] = value
        return 1

    async def delete(self, key):
        self.deleted.append(key)
        self.store.pop(key, None)
        return 1


def _make_storage(fake_redis, prefix="telebot", separator=":"):
    storage = StateRedisStorage.__new__(StateRedisStorage)
    storage.prefix = prefix
    storage.separator = separator
    storage.redis = fake_redis
    return storage


def test_async_migrate_format_is_coroutine_function():
    assert inspect.iscoroutinefunction(StateRedisStorage.migrate_format)


def test_async_migrate_format_migrates_keys_and_deletes_old_key():
    old_key = "telebot_12345"
    payload = {"67890": {"state": "MyStates:name", "data": {"step": 2}}}
    fake_redis = FakeAsyncRedis({old_key: json.dumps(payload)})
    storage = _make_storage(fake_redis, prefix="telebot", separator=":")

    asyncio.run(storage.migrate_format(bot_id=999, prefix="telebot_"))

    new_key = "telebot:999:12345:67890"
    assert fake_redis.hashes == {
        new_key: {
            "state": "MyStates:name",
            "data": json.dumps({"step": 2}),
        }
    }
    assert fake_redis.deleted == [old_key]
    assert old_key not in fake_redis.store


def test_async_migrate_format_no_matching_keys():
    fake_redis = FakeAsyncRedis({"other_12345": "{}"})
    storage = _make_storage(fake_redis, prefix="telebot", separator=":")

    asyncio.run(storage.migrate_format(bot_id=999, prefix="telebot_"))

    assert fake_redis.hashes == {}
    assert fake_redis.deleted == []
    assert "other_12345" in fake_redis.store
