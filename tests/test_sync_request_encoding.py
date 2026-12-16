from email import policy
from email.parser import BytesParser
from urllib.parse import parse_qs, urlsplit

import pytest
import requests

from telebot import apihelper, types


@pytest.fixture
def prepared_requests(monkeypatch):
    captured = []
    with requests.Session() as session:
        def send(request, **kwargs):
            captured.append(request)
            response = requests.Response()
            response.status_code = 200
            response._content = b'{"ok": true, "result": true}'
            return response

        monkeypatch.setattr(session, 'send', send)
        monkeypatch.setattr(apihelper, '_get_req_session', lambda: session)
        monkeypatch.setattr(apihelper, 'RETRY_ON_ERROR', False)
        yield captured


@pytest.mark.parametrize('engine, max_retries', [(None, 3), (1, 3), (1, 1), (2, 3)])
def test_sync_post_sends_long_text_in_body(monkeypatch, prepared_requests, engine, max_retries):
    monkeypatch.setattr(apihelper, 'RETRY_ON_ERROR', engine is not None)
    monkeypatch.setattr(apihelper, 'MAX_RETRIES', max_retries)
    if engine is not None:
        monkeypatch.setattr(apihelper, 'RETRY_ENGINE', engine)

    text = '\u0430' * 4096
    apihelper.send_message('1:fake', text=text, chat_id=123)

    request, = prepared_requests
    assert request.method == 'POST'
    assert not urlsplit(request.url).query
    assert request.headers['Content-Type'] == 'application/x-www-form-urlencoded'
    assert parse_qs(request.body) == {'chat_id': ['123'], 'text': [text]}


def test_sync_post_sends_parameters_alongside_uploaded_file(prepared_requests):
    apihelper._make_request(
        '1:fake', 'sendDocument', method='post',
        params={'chat_id': 123, 'caption': 'sample caption'},
        files={'document': ('sample.txt', b'file content')},
    )

    request, = prepared_requests
    assert not urlsplit(request.url).query
    content_type = request.headers['Content-Type']
    multipart = BytesParser(policy=policy.default).parsebytes(
        f'Content-Type: {content_type}\r\n\r\n'.encode('ascii') + request.body
    )
    assert multipart.get_content_type() == 'multipart/form-data'
    parts = {part.get_param('name', header='Content-Disposition'): part for part in multipart.iter_parts()}
    assert parts['chat_id'].get_payload(decode=True) == b'123'
    assert parts['caption'].get_payload(decode=True) == b'sample caption'
    assert parts['document'].get_filename() == 'sample.txt'
    assert parts['document'].get_payload(decode=True) == b'file content'


def test_sync_get_keeps_query_parameters(prepared_requests):
    apihelper._make_request('1:fake', 'getChat', params={'chat_id': 123})

    request, = prepared_requests
    assert request.method == 'GET'
    assert parse_qs(urlsplit(request.url).query) == {'chat_id': ['123']}
    assert request.body is None


def test_sync_methods_with_large_payloads_send_them_in_post_body(prepared_requests):
    text = '\u0430' * 4096
    caption = '\u6f22' * 1024
    media = types.InputMediaPhoto('existing-file-id', caption=caption)
    checklist = types.InputChecklist('Tasks', [
        types.InputChecklistTask(task_id, '\u0430' * 100) for task_id in range(1, 31)
    ])
    cases = [
        (apihelper.send_message_draft, (1, 1), {'text': text}, 'text'),
        (apihelper.edit_ephemeral_message_text, (1, 2, 1), {'text': text}, 'text'),
        (apihelper.edit_ephemeral_message_text, (1, 2, 1), {
            'rich_message': types.InputRichMessage(blocks=[types.InputRichBlockParagraph(text)]),
        }, 'rich_message'),
        (apihelper.copy_message, (1, 2, 3), {'caption': caption}, 'caption'),
        (apihelper.edit_ephemeral_message_caption, (1, 2, 1), {'caption': caption}, 'caption'),
        (apihelper.send_checklist, ('bc', 1, checklist), {}, 'checklist'),
        (apihelper.edit_message_checklist, ('bc', 1, 2, checklist), {}, 'checklist'),
        (apihelper.send_media_group, (1, [media, media]), {}, 'media'),
        (apihelper.send_paid_media, (1, 1, [types.InputPaidMediaPhoto('existing-file-id')]), {
            'caption': caption,
        }, 'caption'),
        (apihelper.edit_message_media, (media,), {'chat_id': 1, 'message_id': 1}, 'media'),
        (apihelper.edit_ephemeral_message_media, (1, 2, 1, media), {}, 'media'),
    ]

    for helper, args, kwargs, field in cases:
        helper('1:fake', *args, **kwargs)
        request = prepared_requests.pop()
        assert request.method == 'POST', helper.__name__
        assert not urlsplit(request.url).query, helper.__name__
        assert request.headers['Content-Type'] == 'application/x-www-form-urlencoded'
        assert len(request.body) > 8192
        assert field in parse_qs(request.body), helper.__name__


def test_sync_custom_sender_keeps_post_params(monkeypatch):
    def sender(method, url, *, params, files, timeout, proxies):
        assert method == 'post'
        assert params == {'chat_id': '123', 'text': 'hello'}
        assert files is None
        response = requests.Response()
        response.status_code = 200
        response._content = b'{"ok": true, "result": true}'
        return response

    monkeypatch.setattr(apihelper, 'CUSTOM_REQUEST_SENDER', sender)
    assert apihelper.send_message('1:fake', text='hello', chat_id=123) is True
