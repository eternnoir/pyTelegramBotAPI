import sys

sys.path.append('../')

import asyncio
import json

import pytest

from telebot import asyncio_filters, types
from telebot.custom_filters import (
    ChatFilter,
    IsAdminFilter,
    IsDigitFilter,
    IsReplyFilter,
    TextContainsFilter,
    TextFilter,
    TextStartsFilter,
)


def make_message(**fields):
    payload = {
        "message_id": 1,
        "date": 0,
        "chat": {"id": 1, "type": "private"},
        "from": {"id": 1, "is_bot": False, "first_name": "Test"},
    }
    payload.update(fields)
    return types.Message.de_json(json.dumps(payload))


@pytest.fixture
def photo_message():
    return make_message(
        photo=[{"file_id": "f", "file_unique_id": "u", "width": 1, "height": 1}]
    )


@pytest.fixture
def text_message():
    return make_message(text="12345")


def test_text_contains_filter_skips_message_without_text(photo_message):
    assert photo_message.text is None
    assert TextContainsFilter().check(photo_message, "23") is False


def test_text_startswith_filter_skips_message_without_text(photo_message):
    assert TextStartsFilter().check(photo_message, "12") is False


def test_is_digit_filter_skips_message_without_text(photo_message):
    assert IsDigitFilter().check(photo_message) is False


def test_text_filters_still_match_text_messages(text_message):
    assert TextContainsFilter().check(text_message, "23") is True
    assert TextStartsFilter().check(text_message, "12") is True
    assert IsDigitFilter().check(text_message) is True


def test_async_text_filters_skip_message_without_text(photo_message):
    assert asyncio.run(asyncio_filters.TextContainsFilter().check(photo_message, "23")) is False
    assert asyncio.run(asyncio_filters.TextStartsFilter().check(photo_message, "12")) is False
    assert asyncio.run(asyncio_filters.IsDigitFilter().check(photo_message)) is False
    assert asyncio.run(asyncio_filters.TextFilter(contains=["23"]).check(photo_message)) is False
    assert asyncio.run(asyncio_filters.TextFilter(equals="12345", ignore_case=True).check(photo_message)) is False


def test_async_text_filters_still_match_text_messages(text_message):
    assert asyncio.run(asyncio_filters.TextContainsFilter().check(text_message, "23")) is True
    assert asyncio.run(asyncio_filters.TextStartsFilter().check(text_message, "12")) is True
    assert asyncio.run(asyncio_filters.IsDigitFilter().check(text_message)) is True
    captioned = make_message(
        photo=[{"file_id": "f", "file_unique_id": "u", "width": 1, "height": 1}], caption="12345"
    )
    assert asyncio.run(asyncio_filters.TextFilter(contains=["23"]).check(captioned)) is True


@pytest.mark.parametrize(
    "conditions, text",
    [
        ({"equals": "Hi", "contains": ["Hello"]}, "oh, HELLO there"),
        ({"equals": "Hi", "starts_with": "Hello"}, "hello there"),
        ({"contains": ["Good"], "ends_with": "Bye"}, "see you, BYE"),
        ({"starts_with": "Hello", "ends_with": "World"}, "big WORLD"),
        ({"equals": "Hi", "contains": ["Hello"], "starts_with": "Hey", "ends_with": "Bye"}, "see you, bye"),
    ],
)
def test_text_filter_ignore_case_applies_to_every_condition(conditions, text):
    message = make_message(text=text)
    assert TextFilter(**conditions, ignore_case=True).check(message) is True
    assert asyncio.run(asyncio_filters.TextFilter(**conditions, ignore_case=True).check(message)) is True
    assert TextFilter(**conditions).check(message) is False


def test_text_filter_ignore_case_keeps_the_filter_unchanged():
    text_filter = TextFilter(equals="Hi", contains=["Hello"], ignore_case=True)
    assert text_filter.check(make_message(text="HI")) is True
    assert text_filter.equals == "Hi"
    assert text_filter.contains == ["Hello"]


def make_callback_query(**fields):
    payload = {
        "id": "1",
        "chat_instance": "1",
        "from": {"id": 1, "is_bot": False, "first_name": "Test"},
    }
    payload.update(fields)
    return types.CallbackQuery.de_json(json.dumps(payload))


@pytest.mark.parametrize(
    "conditions",
    [
        {"equals": "12345", "ignore_case": True},
        {"contains": ["23"]},
        {"starts_with": "12"},
        {"ends_with": "45"},
    ],
)
def test_text_filter_skips_callback_query_without_data(conditions):
    game_query = make_callback_query(game_short_name="game")
    data_query = make_callback_query(data="12345")
    assert game_query.data is None
    for query, expected in ((game_query, False), (data_query, True)):
        assert TextFilter(**conditions).check(query) is expected
        assert asyncio.run(asyncio_filters.TextFilter(**conditions).check(query)) is expected


class FakeBot:
    def get_chat_member(self, chat_id, user_id):
        return types.ChatMemberMember(types.User(user_id, False, "Test"), "administrator")


class AsyncFakeBot(FakeBot):
    async def get_chat_member(self, chat_id, user_id):
        return super().get_chat_member(chat_id, user_id)


@pytest.mark.parametrize("with_message", [True, False])
def test_message_filters_skip_callback_query_without_message(with_message):
    message = {"message_id": 2, "date": 1, "chat": {"id": 1, "type": "private"}}
    message["reply_to_message"] = {**message, "message_id": 1}
    query = make_callback_query(data="1", **({"message": message} if with_message else {"inline_message_id": "1"}))
    assert ChatFilter().check(query, [1]) is with_message
    assert IsReplyFilter().check(query) is with_message
    assert IsAdminFilter(FakeBot()).check(query) is with_message
    assert asyncio.run(asyncio_filters.ChatFilter().check(query, [1])) is with_message
    assert asyncio.run(asyncio_filters.IsReplyFilter().check(query)) is with_message
    assert asyncio.run(asyncio_filters.IsAdminFilter(AsyncFakeBot()).check(query)) is with_message
