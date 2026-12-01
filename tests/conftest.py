import pytest


@pytest.fixture
def chat_full_info_required_fields():
    return {
        'accent_color_id': 0,
        'max_reaction_count': 0,
        'accepted_gift_types': {
            'unlimited_gifts': False,
            'limited_gifts': False,
            'unique_gifts': False,
            'premium_subscription': False,
            'gifts_from_channels': False,
        },
    }
