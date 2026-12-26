# -*- coding: utf-8 -*-
"""Unit tests for `telebot.async_telebot.AsyncTeleBot`.

These tests are self-contained (no TOKEN/CHAT_ID required) and stub out all
network I/O.
"""
import asyncio
import logging

import pytest

from telebot import types
import telebot.async_telebot as async_telebot
from telebot.async_telebot import AsyncTeleBot, ExceptionHandler
from telebot.asyncio_handler_backends import BaseMiddleware


def _make_fake_me() -> types.User:
    return types.User.de_json({
        "id": 1,
        "is_bot": True,
        "first_name": "Test",
        "username": "test_bot",
    })


@pytest.mark.parametrize(
    'logger_level, expected_count, includes_traceback',
    [
        (logging.DEBUG, 3, True),
        (logging.INFO, 2, False),
        (logging.ERROR, 1, False),
        (None, 0, False),
    ],
)
def test_infinity_polling_honors_logger_level(
        monkeypatch, logger_level, expected_count, includes_traceback):
    class RecordingLogger:
        def __init__(self):
            self.messages = []

        def error(self, message, *args):
            self.messages.append(message % args if args else message)

    bot = AsyncTeleBot('1:fake', validate_token=False)
    logger = RecordingLogger()

    async def fail_polling(*args, **kwargs):
        bot._polling = False
        raise RuntimeError('polling failed')

    async def no_sleep(_seconds):
        return None

    monkeypatch.setattr(async_telebot, 'logger', logger)
    monkeypatch.setattr(async_telebot.asyncio, 'sleep', no_sleep)
    monkeypatch.setattr(bot, '_process_polling', fail_polling)

    asyncio.run(bot.infinity_polling(logger_level=logger_level))

    assert len(logger.messages) == expected_count
    if logger_level:
        assert logger.messages[0] == 'Infinity polling exception: polling failed'
    assert any('Exception traceback:' in message for message in logger.messages) is includes_traceback


def test_process_polling_retains_update_processing_tasks():
    """Regression test for issue #2572.

    Tasks fired by `_process_polling` for `process_new_updates` must be held
    in `self._pending_tasks` while running and discarded on completion, so
    they cannot be garbage-collected mid-execution.
    """
    bot = AsyncTeleBot("1:fake", validate_token=False)

    task_was_tracked_during_run: list[bool] = []
    process_completed = asyncio.Event()

    async def fake_process_new_updates(updates):
        current = asyncio.current_task()
        task_was_tracked_during_run.append(current in bot._pending_tasks)
        process_completed.set()

    async def fake_get_me():
        return _make_fake_me()

    # Deliver a single update batch, then stop polling on the next tick.
    fake_update = types.Update.de_json({"update_id": 1})
    call_count = {"n": 0}

    async def fake_get_updates(*args, **kwargs):
        call_count["n"] += 1
        if call_count["n"] == 1:
            return [fake_update]
        bot._polling = False
        return []

    async def noop():
        return None

    bot.get_me = fake_get_me
    bot.get_updates = fake_get_updates
    bot.process_new_updates = fake_process_new_updates
    bot.close_session = noop  # stub: no real aiohttp session in tests

    async def driver():
        await bot._process_polling(non_stop=True, interval=0, timeout=0)
        # Allow the fire-and-forget task to finish plus one yield for the
        # add_done_callback discard to run. A timeout guards against the
        # stub ever being rewired such that the processing task never runs.
        await asyncio.wait_for(process_completed.wait(), timeout=1)
        await asyncio.sleep(0)

    asyncio.run(driver())

    assert task_was_tracked_during_run == [True], (
        "In-flight processing task must be held by _pending_tasks"
    )
    assert bot._pending_tasks == set(), (
        "Completed processing tasks must be discarded from _pending_tasks"
    )


def _fake_429(retry_after: int):
    from telebot.asyncio_helper import ApiTelegramException

    class _FakeResponse:
        status = 429
        reason = "Too Many Requests"

    result_json = {
        "ok": False,
        "error_code": 429,
        "description": "Too Many Requests",
        "parameters": {"retry_after": retry_after},
    }
    return ApiTelegramException("sendMessage", _FakeResponse(), result_json)


def test_async_antiflood_returns_result_without_retrying_when_ok():
    from telebot.util import async_antiflood

    calls = {"n": 0}

    async def ok(value):
        calls["n"] += 1
        return value

    result = asyncio.run(async_antiflood(ok, "hello"))

    assert result == "hello"
    assert calls["n"] == 1


def test_async_antiflood_sleeps_retry_after_then_succeeds():
    from telebot.util import async_antiflood

    calls = {"n": 0}

    async def flaky():
        calls["n"] += 1
        if calls["n"] == 1:
            raise _fake_429(retry_after=7)
        return "ok"

    sleeps: list[float] = []

    async def fake_sleep(seconds):
        sleeps.append(seconds)

    original_sleep = asyncio.sleep
    asyncio.sleep = fake_sleep  # type: ignore[assignment]
    try:
        result = asyncio.run(async_antiflood(flaky))
    finally:
        asyncio.sleep = original_sleep  # type: ignore[assignment]

    assert result == "ok"
    assert calls["n"] == 2
    assert sleeps == [7], "Must sleep exactly retry_after seconds between attempts"


def test_async_antiflood_propagates_non_429_immediately():
    from telebot.asyncio_helper import ApiTelegramException
    from telebot.util import async_antiflood

    class _FakeResponse:
        status = 400
        reason = "Bad Request"

    err = ApiTelegramException(
        "sendMessage",
        _FakeResponse(),
        {"ok": False, "error_code": 400, "description": "Bad Request"},
    )

    calls = {"n": 0}

    async def boom():
        calls["n"] += 1
        raise err

    try:
        asyncio.run(async_antiflood(boom))
    except ApiTelegramException as raised:
        assert raised is err
    else:
        raise AssertionError("Non-429 error should propagate")

    assert calls["n"] == 1, "Non-429 errors must not trigger a retry"


def test_async_antiflood_final_attempt_propagates_after_budget_exhausted():
    from telebot.asyncio_helper import ApiTelegramException
    from telebot.util import async_antiflood

    calls = {"n": 0}
    budget = 3

    async def always_429():
        calls["n"] += 1
        raise _fake_429(retry_after=1)

    async def fake_sleep(_seconds):
        return None

    original_sleep = asyncio.sleep
    asyncio.sleep = fake_sleep  # type: ignore[assignment]
    try:
        try:
            asyncio.run(async_antiflood(always_429, number_retries=budget))
        except ApiTelegramException:
            pass
        else:
            raise AssertionError("Final 429 must surface once retries are exhausted")
    finally:
        asyncio.sleep = original_sleep  # type: ignore[assignment]

    assert calls["n"] == budget, (
        f"Expected {budget} total attempts, got {calls['n']}"
    )


def _make_updates():
    """Messages of users 1 and 2 and a callback query of user 3, as one getUpdates response."""
    def user(user_id):
        return {"id": user_id, "is_bot": False, "first_name": "User"}

    def message(user_id):
        return {
            "message_id": user_id, "date": 1, "text": "hi", "from": user(user_id),
            "chat": {"id": user_id, "type": "private"},
        }

    return [
        types.Update.de_json({"update_id": 1, "message": message(1)}),
        types.Update.de_json({"update_id": 2, "message": message(2)}),
        types.Update.de_json({"update_id": 3, "callback_query": {
            "id": "3", "from": user(3), "chat_instance": "1", "data": "data",
        }}),
    ]


class _FailingMiddleware(BaseMiddleware):
    """Raises `error` for the updates of user 1 in the `fail_in` method."""

    def __init__(self, calls, fail_in, error):
        super().__init__()
        self.update_types = ['message', 'callback_query']
        self.calls = calls
        self.fail_in = fail_in
        self.error = error

    async def pre_process(self, message, data):
        if self.fail_in == 'pre_process' and message.from_user.id == 1:
            raise self.error

    async def post_process(self, message, data, exception):
        self.calls.append(('post_process', message.from_user.id))
        if self.fail_in == 'post_process' and message.from_user.id == 1:
            raise self.error


class _FailingSensitiveMiddleware(_FailingMiddleware):
    update_sensitive = True

    pre_process_message = pre_process_callback_query = _FailingMiddleware.pre_process
    post_process_message = post_process_callback_query = _FailingMiddleware.post_process


def _make_bot_with_middleware(middleware_class, fail_in, error, exception_handler=None):
    calls = []
    bot = AsyncTeleBot('1:fake', validate_token=False, exception_handler=exception_handler)
    bot.setup_middleware(middleware_class(calls, fail_in, error))

    async def handler(update):
        calls.append(('handler', update.from_user.id))

    bot.register_message_handler(handler)
    bot.register_callback_query_handler(handler, func=lambda call: True)
    return bot, calls


def _poll_batch(bot, updates, done=None):
    """Deliver `updates` as one batch through polling, wait until they are processed and `done` is set."""
    async def get_me():
        return _make_fake_me()

    async def get_updates(*args, **kwargs):
        bot._polling = False
        return updates

    async def close_session():
        return None

    bot.get_me = get_me
    bot.get_updates = get_updates
    bot.close_session = close_session

    async def driver():
        await bot._process_polling(non_stop=True, timeout=0)
        await asyncio.wait_for(asyncio.gather(*bot._pending_tasks), timeout=5)
        if done:
            await asyncio.wait_for(done.wait(), timeout=5)

    asyncio.run(driver())


class _RecordingExceptionHandler(ExceptionHandler):
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.exceptions = []

    async def handle(self, exception):
        self.exceptions.append(exception)
        if self.error:
            raise self.error
        return self.result


@pytest.mark.parametrize('middleware_class', [_FailingMiddleware, _FailingSensitiveMiddleware])
@pytest.mark.parametrize('fail_in', ['pre_process', 'post_process'])
@pytest.mark.parametrize('handled', [True, False, None])
def test_polling_passes_middleware_exception_to_exception_handler(middleware_class, fail_in, handled, caplog):
    error = OSError('middleware failed')
    exception_handler = _RecordingExceptionHandler(handled)
    bot, calls = _make_bot_with_middleware(middleware_class, fail_in, error, exception_handler)

    with caplog.at_level(logging.ERROR, logger='TeleBot'):
        _poll_batch(bot, _make_updates())

    assert exception_handler.exceptions == [error]
    assert ('middleware failed' in caplog.text) is (not handled)
    _assert_only_first_update_failed(calls, fail_in)


@pytest.mark.parametrize('fail_in', ['pre_process', 'post_process'])
def test_polling_continues_if_exception_handler_fails(fail_in, caplog):
    error = OSError('database unavailable')
    exception_handler = _RecordingExceptionHandler(error=RuntimeError('reporting unavailable'))
    bot, calls = _make_bot_with_middleware(_FailingMiddleware, fail_in, error, exception_handler)

    with caplog.at_level(logging.ERROR, logger='TeleBot'):
        _poll_batch(bot, _make_updates())

    assert exception_handler.exceptions == [error]
    logged = [record.exc_info[1] for record in caplog.records if record.exc_info]
    assert logged == [error, exception_handler.error]
    _assert_only_first_update_failed(calls, fail_in)


def _assert_only_first_update_failed(calls, fail_in):
    # The failed update stops where the middleware failed
    failed_update_calls = [name for name, user_id in calls if user_id == 1]
    assert failed_update_calls == ([] if fail_in == 'pre_process' else ['handler', 'post_process'])
    # The other updates of the batch are not affected
    for user_id in (2, 3):
        assert ('handler', user_id) in calls
        assert ('post_process', user_id) in calls


def test_polling_logs_middleware_exception_without_exception_handler(caplog):
    # NotImplementedError() has an empty message, the log must still tell what happened
    bot, calls = _make_bot_with_middleware(_FailingMiddleware, 'pre_process', NotImplementedError())

    with caplog.at_level(logging.ERROR, logger='TeleBot'):
        _poll_batch(bot, _make_updates())

    assert 'NotImplementedError' in caplog.text
    _assert_only_first_update_failed(calls, 'pre_process')


@pytest.mark.parametrize('error, handler_error', [
    (asyncio.CancelledError(), None),
    (OSError('database unavailable'), asyncio.CancelledError()),
])
def test_polling_does_not_suppress_cancellation(error, handler_error):
    exception_handler = _RecordingExceptionHandler(True, handler_error)
    bot, _ = _make_bot_with_middleware(_FailingMiddleware, 'pre_process', error, exception_handler)

    with pytest.raises(asyncio.CancelledError):
        _poll_batch(bot, _make_updates())

    assert exception_handler.exceptions == ([error] if handler_error else [])


@pytest.mark.parametrize('fail_in', ['pre_process', 'post_process'])
def test_direct_call_propagates_middleware_exception(fail_in):
    """A webhook that awaits process_new_updates() must be able to answer with an error."""
    error = OSError('database unavailable')
    exception_handler = _RecordingExceptionHandler(True)
    bot, _ = _make_bot_with_middleware(_FailingMiddleware, fail_in, error, exception_handler)

    async def webhook():
        try:
            await bot.process_new_updates(_make_updates()[:1])
        except OSError as e:
            return 503, e
        return 200, None

    assert asyncio.run(webhook()) == (503, error)
    assert exception_handler.exceptions == []


def test_direct_call_from_polled_handler_propagates_middleware_exception():
    error = OSError('database unavailable')
    bot, _ = _make_bot_with_middleware(_FailingMiddleware, 'pre_process', error)
    caught = []

    async def handler(call):
        try:
            await bot.process_new_updates(_make_updates()[:1])
        except OSError as e:
            caught.append(e)

    bot.callback_query_handlers.clear()
    bot.register_callback_query_handler(handler, func=lambda call: True)
    _poll_batch(bot, _make_updates()[2:])

    assert caught == [error]


def test_direct_call_from_update_listener_propagates_middleware_exception():
    error = OSError('database unavailable')
    exception_handler = _RecordingExceptionHandler(True)
    bot, calls = _make_bot_with_middleware(_FailingMiddleware, 'pre_process', error, exception_handler)
    direct_update, polled_update, _ = _make_updates()
    caught = []
    listener_done = asyncio.Event()

    async def listener(messages):
        if messages[0].from_user.id != 2:
            return  # notified about its own direct call
        try:
            await bot.process_new_updates([direct_update])
        except OSError as e:
            caught.append(e)
        finally:
            listener_done.set()

    bot.set_update_listener(listener)
    _poll_batch(bot, [polled_update], listener_done)

    assert len(caught) == 1 and caught[0] is error
    assert exception_handler.exceptions == []
    assert ('handler', 2) in calls


def test_polling_isolates_middleware_exception_with_update_listener():
    error = OSError('database unavailable')
    exception_handler = _RecordingExceptionHandler(True)
    bot, calls = _make_bot_with_middleware(_FailingMiddleware, 'pre_process', error, exception_handler)
    notified = []

    async def listener(messages):
        notified.extend(message.from_user.id for message in messages)

    bot.set_update_listener(listener)
    _poll_batch(bot, _make_updates())

    assert notified == [1, 2]
    assert exception_handler.exceptions == [error]
    _assert_only_first_update_failed(calls, 'pre_process')
