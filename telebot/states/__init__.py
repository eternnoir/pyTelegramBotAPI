"""
Contains classes for states and state groups.
"""

from telebot import types


class State:
    """
    Class representing a state.

    .. code-block:: python3

        class MyStates(StatesGroup):
            my_state = State() # returns my_state:State string.
    """

    def __init__(self) -> None:
        self.name: str = None
        self.group: StatesGroup = None

    def __str__(self) -> str:
        return f"<{self.name}>"


class StatesGroup:
    """
    Class representing common states.

    .. code-block:: python3

        class MyStates(StatesGroup):
            my_state = State() # returns my_state:State string.
    """

    def __init_subclass__(cls) -> None:
        state_list = []
        for name, value in cls.__dict__.items():
            if (
                not name.startswith("__")
                and not callable(value)
                and isinstance(value, State)
            ):
                # change value of that variable
                value.name = ":".join((cls.__name__, name))
                value.group = cls
                state_list.append(value)
        cls._state_list = state_list

    @classmethod
    def state_list(self):
        return self._state_list


def resolve_context(message, bot_id: int) -> tuple:
    # chat_id, user_id, business_connection_id, bot_id, message_thread_id

    # message, edited_message, channel_post, edited_channel_post, business_message, edited_business_message
    if isinstance(message, types.Message):
        return (
            message.chat.id,
            message.from_user.id if message.from_user is not None else None,
            message.business_connection_id,
            bot_id,
            message.message_thread_id if message.is_topic_message else None,
        )
    elif isinstance(message, types.CallbackQuery):  # callback_query
        callback_message = message.message
        if callback_message is None:
            return (None, message.from_user.id, None, bot_id, None)
        if isinstance(callback_message, types.InaccessibleMessage):
            return (callback_message.chat.id, message.from_user.id, None, bot_id, None)
        return (
            callback_message.chat.id,
            message.from_user.id,
            callback_message.business_connection_id,
            bot_id,
            (
                callback_message.message_thread_id
                if callback_message.is_topic_message
                else None
            ),
        )
    elif isinstance(message, types.BusinessConnection):  # business_connection
        return (message.user_chat_id, message.user.id, message.id, bot_id, None)
    elif isinstance(
        message, types.BusinessMessagesDeleted
    ):  # deleted_business_messages
        return (
            message.chat.id,
            message.chat.id,
            message.business_connection_id,
            bot_id,
            None,
        )
    elif isinstance(message, types.MessageReactionUpdated):  # message_reaction
        actor = message.user if message.user is not None else message.actor_chat
        return (message.chat.id, actor.id if actor is not None else None, None, bot_id, None)
    elif isinstance(
        message, types.MessageReactionCountUpdated
    ):  # message_reaction_count
        return (message.chat.id, None, None, bot_id, None)
    elif isinstance(message, types.InlineQuery):  # inline_query
        return (None, message.from_user.id, None, bot_id, None)
    elif isinstance(message, types.WidgetQuery):  # widget_query
        chat_id = message.chat.id if message.chat is not None else None
        return (chat_id, message.from_user.id, None, bot_id, None)
    elif isinstance(message, types.SharedWidgetQuery):  # shared_widget_query
        return (None, message.from_user.id, None, bot_id, None)
    elif isinstance(message, types.ChosenInlineResult):  # chosen_inline_result
        return (None, message.from_user.id, None, bot_id, None)
    elif isinstance(message, types.ShippingQuery):  # shipping_query
        return (None, message.from_user.id, None, bot_id, None)
    elif isinstance(message, types.PreCheckoutQuery):  # pre_checkout_query
        return (None, message.from_user.id, None, bot_id, None)
    elif isinstance(message, types.PaidMediaPurchased):  # purchased_paid_media
        return (None, message.from_user.id, None, bot_id, None)
    elif isinstance(message, (types.ManagedBotUpdated, types.BotSubscriptionUpdated)):  # managed_bot, subscription
        return (None, message.user.id, None, bot_id, None)
    elif isinstance(message, types.MessageGenerationStopped):  # stopped_message_generation
        return (message.chat.id, None, None, bot_id, message.message_thread_id)
    elif isinstance(message, types.Poll):  # poll
        raise ValueError('Cannot resolve state context for a poll without a chat or user.')
    elif isinstance(message, types.PollAnswer):  # poll_answer
        if message.user is not None:
            return (None, message.user.id, None, bot_id, None)
        return (message.voter_chat.id if message.voter_chat is not None else None, None, None, bot_id, None)
    elif isinstance(message, types.ChatMemberUpdated):  # chat_member # my_chat_member
        return (message.chat.id, message.from_user.id, None, bot_id, None)
    elif isinstance(message, types.ChatJoinRequest):  # chat_join_request
        return (message.chat.id, message.from_user.id, None, bot_id, None)
    elif isinstance(message, types.ChatBoostRemoved):  # removed_chat_boost
        user = message.source.user if message.source is not None else None
        return (
            message.chat.id,
            user.id if user is not None else None,
            None,
            bot_id,
            None,
        )
    elif isinstance(message, types.ChatBoostUpdated):  # chat_boost
        user = message.boost.source.user if message.boost.source is not None else None
        return (
            message.chat.id,
            user.id if user is not None else None,
            None,
            bot_id,
            None,
        )
    else:
        pass  # not yet supported :(
