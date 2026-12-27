import asyncio
import inspect
import json

from telebot.asyncio_storage.redis_storage import StateRedisStorage


class FakeAsyncRedis:
    def __init__(self, initial_keys):
        self.store = dict(initial_keys)
        self.hashes = {}
        self.hset_calls = []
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

    async def hset(self, name, key=None, value=None, mapping=None):
        if mapping is not None:
            for field, val in mapping.items():
                if val is None:
                    raise ValueError(f"Invalid input of type: 'NoneType' for field {field!r}")
            self.hset_calls.append((name, dict(mapping)))
            self.hashes.setdefault(name, {}).update(mapping)
            return len(mapping)
        if value is None:
            raise ValueError(f"Invalid input of type: 'NoneType' for field {key!r}")
        self.hset_calls.append((name, {key: value}))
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


def test_async_migrate_format_migrates_multiple_users_and_deletes_old_key():
    old_key = "telebot_12345"
    payload = {
        "67890": {"state": "MyStates:name", "data": {"step": 2}},
        "11111": {"state": "MyStates:age", "data": {"age": 30}},
    }
    fake_redis = FakeAsyncRedis({old_key: json.dumps(payload)})
    storage = _make_storage(fake_redis, prefix="telebot", separator=":")

    asyncio.run(storage.migrate_format(bot_id=999, prefix="telebot_"))

    assert fake_redis.hashes == {
        "telebot:999:12345:67890": {
            "state": "MyStates:name",
            "data": json.dumps({"step": 2}),
        },
        "telebot:999:12345:11111": {
            "state": "MyStates:age",
            "data": json.dumps({"age": 30}),
        },
    }
    assert fake_redis.deleted == [old_key]
    assert old_key not in fake_redis.store


def test_async_migrate_format_empty_record_followed_by_another_key():
    empty_key = "telebot_100"
    next_key = "telebot_200"
    payload = {"222": {"state": "Flow:done", "data": {"ok": True}}}
    fake_redis = FakeAsyncRedis(
        {
            empty_key: json.dumps({}),
            next_key: json.dumps(payload),
        }
    )
    storage = _make_storage(fake_redis, prefix="telebot", separator=":")

    asyncio.run(storage.migrate_format(bot_id=999, prefix="telebot_"))

    assert fake_redis.hashes == {
        "telebot:999:200:222": {
            "state": "Flow:done",
            "data": json.dumps({"ok": True}),
        }
    }
    assert fake_redis.deleted == [empty_key, next_key]
    assert empty_key not in fake_redis.store
    assert next_key not in fake_redis.store


def test_async_migrate_format_preserves_data_when_state_is_none():
    old_key = "telebot_12345"
    payload = {"67890": {"state": None, "data": {"draft": "hello"}}}
    fake_redis = FakeAsyncRedis({old_key: json.dumps(payload)})
    storage = _make_storage(fake_redis, prefix="telebot", separator=":")

    asyncio.run(storage.migrate_format(bot_id=999, prefix="telebot_"))

    new_key = "telebot:999:12345:67890"
    assert fake_redis.hashes == {
        new_key: {
            "data": json.dumps({"draft": "hello"}),
        }
    }
    assert "state" not in fake_redis.hashes[new_key]
    assert fake_redis.hset_calls == [(new_key, {"data": json.dumps({"draft": "hello"})})]
    assert fake_redis.deleted == [old_key]


def test_async_migrate_format_no_matching_keys():
    fake_redis = FakeAsyncRedis({"other_12345": "{}"})
    storage = _make_storage(fake_redis, prefix="telebot", separator=":")

    asyncio.run(storage.migrate_format(bot_id=999, prefix="telebot_"))

    assert fake_redis.hashes == {}
    assert fake_redis.deleted == []
    assert "other_12345" in fake_redis.store
