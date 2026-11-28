import json
from typing import get_args

import pytest

from telebot import types


@pytest.mark.parametrize(
    'class_name, required_field, required_value, extra_options',
    [
        ('InputWidgetMessageContent', 'html', '<p>Hello</p>', {
            'width': 200, 'height': 50, 'public_data': '', 'allow_queries': False, 'is_shared': True,
        }),
        ('InputSharedWidgetMessageContent', 'widget_id', 'widget-id', {}),
    ],
)
def test_widget_message_content(class_name, required_field, required_value, extra_options):
    content_class = getattr(types, class_name)
    assert content_class in get_args(types.InputMessageContent)
    assert content_class(required_value).to_dict() == {required_field: required_value}
    assert 'caption_entities' not in content_class(required_value, caption_entities=[]).to_dict()

    entity = types.MessageEntity('bold', 0, 4)
    content = content_class(
        required_value, chat_data='', caption='Test', parse_mode='HTML',
        show_caption_above_media=False, **extra_options,
    )
    expected = {
        required_field: required_value, 'chat_data': '', 'caption': 'Test',
        'parse_mode': 'HTML', 'show_caption_above_media': False, **extra_options,
    }
    assert content.to_dict() == expected

    content.parse_mode = None
    content.caption_entities = [entity]
    del expected['parse_mode']
    expected['caption_entities'] = [entity.to_dict()]
    result = types.InlineQueryResultArticle('result-id', 'Widget', content)
    assert json.loads(result.to_json())['input_message_content'] == expected
