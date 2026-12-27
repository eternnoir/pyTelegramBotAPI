import json
from collections import UserString
import pytest

from telebot import types
from telebot.callback_data import CallbackData


def make_callback_query(**fields):
    payload = {
        "id": "1",
        "from": {"id": 1, "is_bot": False, "first_name": "Test"},
        "chat_instance": "instance",
    }
    payload.update(fields)
    return types.CallbackQuery.de_json(json.dumps(payload))


def test_callback_data_filter_returns_false_when_query_data_is_none():
    factory = CallbackData("product_id", prefix="products")
    query = make_callback_query(game_short_name="tetris")

    assert query.data is None
    assert factory.filter().check(query) is False
    assert factory.filter(product_id="42").check(query) is False


def test_callback_data_parse_raises_value_error_for_none():
    factory = CallbackData("product_id", prefix="products")

    with pytest.raises(ValueError, match="Callback data cannot be None"):
        factory.parse(None)


def test_callback_data_parse_supports_user_string():
    factory = CallbackData("product_id", prefix="products")

    assert factory.parse(UserString("products:42")) == {"@": "products", "product_id": "42"}


def test_callback_data_parse_and_filter_still_match_valid_data():
    factory = CallbackData("product_id", prefix="products")
    raw = factory.new(product_id="42")
    query = make_callback_query(data=raw)

    assert factory.parse(raw) == {"@": "products", "product_id": "42"}
    assert factory.filter(product_id="42").check(query) is True
    assert factory.filter(product_id="99").check(query) is False
