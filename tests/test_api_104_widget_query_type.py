import pytest

from telebot import types


@pytest.fixture
def wallet_card():
    return {
        'address': 'wallet',
        'amount': '42',
        'background_nft_address': 'nft',
        'stickers': [{
            'position': {'x_percentage': 50, 'y_percentage': 50, 'width_percentage': 25,
                         'height_percentage': 25, 'rotation_angle': 0, 'corner_radius_percentage': 0},
            'nft': {
                'address': 'nft', 'index': '1', 'name': 'Sticker', 'description': 'Wallet sticker',
                'attributes': [{'trait_type': 'Color', 'value': 'Blue'}],
            },
        }],
    }


def assert_wallet_card(card):
    assert isinstance(card, types.TonWalletCard)
    assert card.address == 'wallet'
    assert card.amount == '42'
    assert card.background_nft_address == 'nft'
    sticker, = card.stickers
    assert isinstance(sticker, types.TonWalletCardSticker)
    assert isinstance(sticker.position, types.AreaPosition)
    assert sticker.position.to_dict() == {
        'x_percentage': 50, 'y_percentage': 50, 'width_percentage': 25,
        'height_percentage': 25, 'rotation_angle': 0, 'corner_radius_percentage': 0,
    }
    assert isinstance(sticker.nft, types.TonNft)
    assert sticker.nft.address == 'nft'
    assert sticker.nft.index == '1'
    assert sticker.nft.collection_address is None
    assert sticker.nft.gift is None
    attribute, = sticker.nft.attributes
    assert isinstance(attribute, types.TonNftAttribute)
    assert attribute.trait_type == 'Color'
    assert attribute.value == 'Blue'


def test_chat_full_info_wallet_card(wallet_card, chat_full_info_required_fields):
    payload = {'id': 2, 'type': 'private', **chat_full_info_required_fields}
    chat = types.ChatFullInfo.de_json(dict(payload, ton_wallet_card=wallet_card))
    assert_wallet_card(chat.ton_wallet_card)
    assert types.ChatFullInfo.de_json(payload).ton_wallet_card is None


@pytest.mark.parametrize('update_type', ['widget_query', 'shared_widget_query'])
@pytest.mark.parametrize('query_type,expected_class', [
    ({'type': 'data'}, 'WidgetQueryTypeData'),
    ({'type': 'sign_data', 'wallet': {'address': 'wallet', 'amount': '42', 'public_key': 'key', 'state_init': 'state'},
      'sign_data': 'signed'}, 'WidgetQueryTypeSignData'),
    ({'type': 'sent_transaction', 'wallet': {'address': 'wallet', 'amount': '42'}, 'msg_hash': 'hash'},
     'WidgetQueryTypeSentTransaction'),
])
def test_widget_query_type_in_update(update_type, query_type, expected_class, wallet_card):
    if query_type['type'] == 'data':
        query_type = {**query_type, 'wallet_card': wallet_card}
    query = {'id': 'query', 'from': {'id': 2, 'is_bot': False, 'first_name': 'User'},
             'type': query_type, 'data': 'click', 'widget_id': 'shared'}
    if update_type == 'widget_query':
        query['chat_instance'] = 'chat-instance'
    update = types.Update.de_json({'update_id': 1, update_type: query})
    result = getattr(update, update_type).type
    assert isinstance(result, getattr(types, expected_class))
    assert result.type == query_type['type']
    if result.type == 'data':
        assert_wallet_card(result.wallet_card)
    else:
        assert isinstance(result.wallet, types.WidgetQueryWallet)
        assert result.wallet.address == 'wallet'
        assert result.wallet.amount == '42'
        if result.type == 'sign_data':
            assert result.wallet.public_key == 'key'
            assert result.wallet.state_init == 'state'
            assert result.sign_data == 'signed'
        else:
            assert result.wallet.public_key is None
            assert result.wallet.state_init is None
            assert result.msg_hash == 'hash'


def test_widget_query_type_unknown():
    with pytest.raises(ValueError):
        types.WidgetQueryType.de_json({'type': 'unknown'})


def test_story_area_position_compatibility(monkeypatch):
    warnings = []
    monkeypatch.setattr(types, 'log_deprecation_warning', warnings.append)
    current = types.AreaPosition(50, 50, 25, 25, 0, 0)
    assert warnings == []
    legacy = types.StoryAreaPosition(50, 50, 25, 25, 0, 0)
    assert len(warnings) == 1
    assert 'StoryAreaPosition is deprecated. Use AreaPosition instead.' == warnings[0]
    assert isinstance(legacy, types.AreaPosition)
    assert current.to_dict() == legacy.to_dict()
    assert current.to_json() == legacy.to_json()
    area_type = types.StoryAreaTypeLink('https://example.com')
    assert types.StoryArea(current, area_type).to_dict() == types.StoryArea(legacy, area_type).to_dict()
