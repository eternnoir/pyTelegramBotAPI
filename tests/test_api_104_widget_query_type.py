import pytest

from telebot import types


@pytest.mark.parametrize('update_type', ['widget_query', 'shared_widget_query'])
@pytest.mark.parametrize('query_type,expected_class', [
    ({'type': 'data', 'wallet_card': {'address': 'wallet', 'amount': '1', 'stickers': []}}, 'WidgetQueryTypeData'),
    ({'type': 'sign_data', 'wallet': {'address': 'wallet', 'amount': '42', 'public_key': 'key', 'state_init': 'state'},
      'sign_data': 'signed'}, 'WidgetQueryTypeSignData'),
    ({'type': 'sent_transaction', 'wallet': {'address': 'wallet', 'amount': '42'}, 'msg_hash': 'hash'},
     'WidgetQueryTypeSentTransaction'),
])
def test_widget_query_type_in_update(update_type, query_type, expected_class):
    query = {'id': 'query', 'from': {'id': 2, 'is_bot': False, 'first_name': 'User'},
             'type': query_type, 'data': 'click', 'widget_id': 'shared'}
    if update_type == 'widget_query':
        query['chat_instance'] = 'chat-instance'
    update = types.Update.de_json({'update_id': 1, update_type: query})
    result = getattr(update, update_type).type
    assert isinstance(result, getattr(types, expected_class))
    assert result.type == query_type['type']
    if result.type == 'data':
        assert result.wallet_card is None  # TODO(4.1): verify TonWalletCard deserialization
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
