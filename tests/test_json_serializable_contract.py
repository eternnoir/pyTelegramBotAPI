import json

import pytest

from telebot import types


SERIALIZABLE_TYPES = [
    cls
    for name, cls in vars(types).items()
    if isinstance(cls, type)
    and cls.__module__ == types.__name__
    and name == cls.__name__
    and cls is not types.JsonSerializable
    and (issubclass(cls, types.JsonSerializable) or callable(getattr(cls, 'to_json', None)))
]


def test_json_serializable_supplies_json_for_dictionary_subclasses():
    class Example(types.JsonSerializable):
        def to_dict(self):
            return {'value': False}

    assert isinstance(Example(), types.Dictionaryable)
    assert json.loads(Example().to_json()) == {'value': False}


@pytest.mark.parametrize('cls', SERIALIZABLE_TYPES, ids=lambda cls: cls.__name__)
def test_serializable_type_uses_shared_json_method(cls):
    assert issubclass(cls, types.JsonSerializable)
    assert cls.to_json is types.JsonSerializable.to_json


@pytest.mark.parametrize(
    ('make_value', 'expected'),
    [
        (lambda: types.ForceReply(selective=False, input_field_placeholder=''),
         {'force_reply': True, 'selective': False}),
        (lambda: types.ReplyKeyboardRemove(selective=False),
         {'remove_keyboard': True, 'selective': False}),
        (lambda: types.ReplyKeyboardMarkup(resize_keyboard=False, input_field_placeholder='Text'),
         {'keyboard': [], 'resize_keyboard': False, 'input_field_placeholder': 'Text'}),
        (lambda: types.BotCommandScopeChatMember(-123, 42),
         {'type': 'chat_member', 'chat_id': -123, 'user_id': 42}),
        (lambda: types.BotCommandScopeChatMember(0, 0), {'type': 'chat_member'}),
        (lambda: types.ShippingOption('id', 'Title').add_price(types.LabeledPrice('Fee', 10)),
         {'id': 'id', 'title': 'Title', 'prices': [{'label': 'Fee', 'amount': 10}]}),
        (types.MenuButtonCommands, {'type': 'commands'}),
        (lambda: types.MenuButtonWebApp('Open', types.WebAppInfo('https://example.com')),
         {'type': 'web_app', 'text': 'Open', 'web_app': {'url': 'https://example.com'}}),
        (lambda: types.StoryAreaTypeLink('https://example.com'),
         {'type': 'link', 'url': 'https://example.com'}),
    ],
    ids=['force-reply', 'keyboard-remove', 'keyboard-markup', 'chat-member-scope',
         'empty-scope-ids', 'shipping-option', 'menu-commands', 'menu-web-app', 'story-link'],
)
def test_json_payload_is_preserved(make_value, expected):
    assert json.loads(make_value().to_json()) == expected
