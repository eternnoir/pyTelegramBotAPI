import pytest

from telebot import types
from telebot.states import resolve_context


USER = {'id': 42, 'is_bot': False, 'first_name': 'User'}
CHAT = {'id': -100, 'type': 'channel'}
ACTOR_CHAT = {'id': -200, 'type': 'channel'}
GIVEAWAY = {'source': 'giveaway', 'giveaway_message_id': 10}


@pytest.mark.parametrize('model, payload, expected', [
    (types.PaidMediaPurchased, {'from': USER, 'paid_media_payload': 'media'}, (None, 42, None, 1, None)),
    (types.ManagedBotUpdated, {'user': USER, 'bot': USER}, (None, 42, None, 1, None)),
    (types.BotSubscriptionUpdated, {'user': USER, 'invoice_payload': 'invoice', 'state': 'active'},
     (None, 42, None, 1, None)),
    (types.MessageGenerationStopped, {'chat': CHAT, 'draft_id': 10, 'message_thread_id': 7},
     (-100, None, None, 1, 7)),
    (types.Message, {'message_id': 10, 'date': 1, 'chat': CHAT, 'text': 'Post'},
     (-100, None, None, 1, None)),
    (types.CallbackQuery, {'id': 'q', 'from': USER, 'chat_instance': 'c', 'inline_message_id': 'i'},
     (None, 42, None, 1, None)),
    (types.CallbackQuery, {'id': 'q', 'from': USER, 'chat_instance': 'c',
                           'message': {'chat': CHAT, 'date': 0, 'message_id': 10}},
     (-100, 42, None, 1, None)),
    (types.MessageReactionUpdated, {'chat': CHAT, 'actor_chat': ACTOR_CHAT, 'message_id': 10,
                                    'date': 1, 'old_reaction': [], 'new_reaction': []},
     (-100, -200, None, 1, None)),
    (types.PollAnswer, {'poll_id': 'p', 'voter_chat': ACTOR_CHAT, 'option_ids': [0],
                       'option_persistent_ids': ['option']},
     (-200, None, None, 1, None)),
    (types.ChatBoostUpdated, {'chat': CHAT, 'boost': {'boost_id': 'b', 'add_date': 1,
                                                    'expiration_date': 2, 'source': GIVEAWAY}},
     (-100, None, None, 1, None)),
    (types.ChatBoostRemoved, {'chat': CHAT, 'boost_id': 'b', 'remove_date': 2, 'source': GIVEAWAY},
     (-100, None, None, 1, None)),
])
def test_resolve_state_context(model, payload, expected):
    assert resolve_context(model.de_json(payload), bot_id=1) == expected


def test_poll_has_no_state_context():
    poll = types.Poll.de_json({
        'id': 'p', 'question': 'Question', 'options': [], 'total_voter_count': 0,
        'is_closed': False, 'is_anonymous': True, 'type': 'regular', 'allows_multiple_answers': False,
    })
    with pytest.raises(ValueError, match='poll without a chat or user'):
        resolve_context(poll, bot_id=1)
