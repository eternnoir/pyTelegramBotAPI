import asyncio
import io
from pathlib import Path

import pytest

from telebot import TeleBot, apihelper, asyncio_helper
from telebot.async_telebot import AsyncTeleBot


class FakeSyncResponse:
    def __init__(self, payload=b'', status_code=200, reason='OK', error_after=None):
        self._payload = payload
        self.status_code = status_code
        self.reason = reason
        self.error_after = error_after
        self.iter_content_calls = []
        self.closed = False

    @property
    def content(self):
        return self._payload

    @property
    def text(self):
        return self._payload.decode('utf-8')

    def iter_content(self, chunk_size=1, decode_unicode=False):
        self.iter_content_calls.append(chunk_size)
        if self.error_after == 0:
            raise ConnectionError('simulated stream error')
        sent_chunks = 0
        for i in range(0, len(self._payload), chunk_size):
            yield self._payload[i:i + chunk_size]
            sent_chunks += 1
            if self.error_after is not None and sent_chunks >= self.error_after:
                raise ConnectionError('simulated stream error')

    def close(self):
        self.closed = True


class FakeSyncSession:
    def __init__(self, response):
        self.response = response
        self.calls = []
        self.closed = False

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response

    def close(self):
        self.closed = True


class FakeAsyncContent:
    def __init__(self, payload, error_after=None):
        self._payload = payload
        self.error_after = error_after
        self.iter_chunked_calls = []

    async def iter_chunked(self, chunk_size):
        self.iter_chunked_calls.append(chunk_size)
        if self.error_after == 0:
            raise ConnectionError('simulated stream error')
        sent_chunks = 0
        for i in range(0, len(self._payload), chunk_size):
            yield self._payload[i:i + chunk_size]
            sent_chunks += 1
            if self.error_after is not None and sent_chunks >= self.error_after:
                raise ConnectionError('simulated stream error')


class FakeAsyncResponse:
    def __init__(self, payload=b'', status=200, reason='OK', error_after=None):
        self._payload = payload
        self.status = status
        self.reason = reason
        self.request_info = ('GET', 'https://api.telegram.org/file/test')
        self.content = FakeAsyncContent(payload, error_after=error_after)
        self.read_called = False
        self.closed = False

    async def read(self):
        self.read_called = True
        return self._payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        self.closed = True
        return False


class FakeAsyncSession:
    def __init__(self, response):
        self.response = response
        self.calls = []
        self.closed = False

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response

    async def close(self):
        self.closed = True


class FakeAsyncSessionManager:
    def __init__(self, session):
        self.session = session

    async def get_session(self):
        return self.session


def _install_sync(monkeypatch, response, ttl=600):
    session = FakeSyncSession(response)
    monkeypatch.setattr(apihelper, '_get_req_session', lambda reset=False: session)
    monkeypatch.setattr(apihelper, 'SESSION_TIME_TO_LIVE', ttl)
    return session


def _install_async(monkeypatch, response):
    session = FakeAsyncSession(response)
    manager = FakeAsyncSessionManager(session)
    monkeypatch.setattr(asyncio_helper, 'session_manager', manager)
    return session


@pytest.mark.parametrize('use_pathlib', [False, True])
def test_sync_download_file_to_path_streams_chunks(monkeypatch, tmp_path, use_pathlib):
    payload = b'abcdefghijklmno'
    response = FakeSyncResponse(payload)
    session = _install_sync(monkeypatch, response)
    destination = tmp_path / 'file.bin'
    if not use_pathlib:
        destination = str(destination)

    written = apihelper.download_file_to(
        '1:fake', 'photos/file.bin', destination, chunk_size=4
    )

    assert written == len(payload)
    assert Path(destination).read_bytes() == payload
    assert response.iter_content_calls == [4]
    assert response.closed is True
    assert session.closed is False
    url, kwargs = session.calls[0]
    assert url.endswith('/file/bot1:fake/photos/file.bin')
    assert kwargs['stream'] is True
    assert kwargs['proxies'] == apihelper.proxy


def test_sync_download_file_to_file_like_object(monkeypatch):
    payload = b'0123456789abcdef'
    response = FakeSyncResponse(payload)
    _install_sync(monkeypatch, response)
    destination = io.BytesIO()

    written = apihelper.download_file_to(
        '1:fake', 'file.bin', destination, chunk_size=5
    )

    assert written == len(payload)
    assert destination.getvalue() == payload
    assert response.iter_content_calls == [5]
    assert response.closed is True


def test_sync_download_file_to_closes_one_time_session(monkeypatch):
    response = FakeSyncResponse(b'data')
    session = _install_sync(monkeypatch, response, ttl=0)

    apihelper.download_file_to('1:fake', 'file.bin', io.BytesIO())

    assert response.closed is True
    assert session.closed is True


@pytest.mark.parametrize('status_code', [404, 500])
def test_sync_download_file_to_http_error(monkeypatch, tmp_path, status_code):
    response = FakeSyncResponse(b'not found', status_code=status_code, reason='Error')
    _install_sync(monkeypatch, response)
    destination = tmp_path / 'file.bin'
    destination.write_bytes(b'unchanged')
    missing_destination = tmp_path / 'missing.bin'

    with pytest.raises(apihelper.ApiHTTPException) as exc_info:
        apihelper.download_file_to('1:fake', 'missing.bin', destination)

    assert exc_info.value.result is response
    assert response.closed is True
    assert destination.read_bytes() == b'unchanged'

    with pytest.raises(apihelper.ApiHTTPException):
        apihelper.download_file_to('1:fake', 'missing.bin', missing_destination)
    assert not missing_destination.exists()


def test_sync_download_file_to_rejects_invalid_chunk_size(monkeypatch):
    response = FakeSyncResponse(b'data')
    session = _install_sync(monkeypatch, response)

    with pytest.raises(ValueError):
        apihelper.download_file_to('1:fake', 'file.bin', io.BytesIO(), chunk_size=0)

    assert session.calls == []


def test_sync_download_file_to_empty_response_creates_empty_file(monkeypatch, tmp_path):
    response = FakeSyncResponse(b'')
    _install_sync(monkeypatch, response)
    destination = tmp_path / 'empty.bin'

    written = apihelper.download_file_to('1:fake', 'empty.bin', destination)

    assert written == 0
    assert destination.exists()
    assert destination.read_bytes() == b''
    assert response.closed is True


def test_sync_download_file_to_error_before_first_chunk_keeps_destination(
        monkeypatch, tmp_path):
    response = FakeSyncResponse(b'abcdef', error_after=0)
    _install_sync(monkeypatch, response)
    destination = tmp_path / 'file.bin'
    destination.write_bytes(b'unchanged')
    missing_destination = tmp_path / 'missing.bin'

    with pytest.raises(ConnectionError):
        apihelper.download_file_to('1:fake', 'file.bin', destination)

    assert destination.read_bytes() == b'unchanged'

    with pytest.raises(ConnectionError):
        apihelper.download_file_to('1:fake', 'file.bin', missing_destination)

    assert not missing_destination.exists()
    assert response.closed is True


def test_sync_download_file_to_mid_stream_error_removes_partial_file(
        monkeypatch, tmp_path):
    response = FakeSyncResponse(b'abcdefghij', error_after=1)
    _install_sync(monkeypatch, response)
    destination = tmp_path / 'file.bin'
    destination.write_bytes(b'old content')

    with pytest.raises(ConnectionError):
        apihelper.download_file_to(
            '1:fake', 'file.bin', destination, chunk_size=3
        )

    assert not destination.exists()
    assert response.closed is True


def test_sync_iter_download_file_rejects_invalid_chunk_size(monkeypatch):
    response = FakeSyncResponse(b'data')
    session = _install_sync(monkeypatch, response)

    with pytest.raises(ValueError):
        list(apihelper.iter_download_file('1:fake', 'file.bin', chunk_size=0))

    assert session.calls == []


def test_sync_iter_download_file_closes_response_on_stream_error(monkeypatch):
    response = FakeSyncResponse(b'abcdefghij', error_after=1)
    _install_sync(monkeypatch, response)

    generator = apihelper.iter_download_file('1:fake', 'file.bin', chunk_size=3)
    assert next(generator) == b'abc'
    with pytest.raises(ConnectionError):
        next(generator)
    assert response.closed is True


def test_sync_iter_download_file_yields_chunks_and_closes_early(monkeypatch):
    payload = b'abcdefghij'
    response = FakeSyncResponse(payload)
    _install_sync(monkeypatch, response)

    generator = apihelper.iter_download_file('1:fake', 'file.bin', chunk_size=3)
    first = next(generator)
    assert first == b'abc'
    generator.close()
    assert response.closed is True

    response = FakeSyncResponse(payload)
    _install_sync(monkeypatch, response)
    chunks = list(apihelper.iter_download_file('1:fake', 'file.bin', chunk_size=3))
    assert chunks == [b'abc', b'def', b'ghi', b'j']
    assert b''.join(chunks) == payload
    assert response.closed is True


def test_sync_iter_download_file_http_error(monkeypatch):
    response = FakeSyncResponse(b'error', status_code=404, reason='Not Found')
    _install_sync(monkeypatch, response)

    with pytest.raises(apihelper.ApiHTTPException):
        list(apihelper.iter_download_file('1:fake', 'missing.bin'))

    assert response.closed is True


def test_sync_download_file_remains_unchanged(monkeypatch):
    payload = b'legacy-bytes'
    response = FakeSyncResponse(payload)
    session = _install_sync(monkeypatch, response)

    result = apihelper.download_file('1:fake', 'file.bin')

    assert result == payload
    assert isinstance(result, bytes)
    url, kwargs = session.calls[0]
    assert url.endswith('/file/bot1:fake/file.bin')
    assert 'stream' not in kwargs
    assert response.closed is False


def test_sync_telebot_streaming_methods(monkeypatch, tmp_path):
    payload = b'telebot-stream'
    response = FakeSyncResponse(payload)
    _install_sync(monkeypatch, response)
    bot = TeleBot('1:fake', validate_token=False)
    destination = tmp_path / 'out.bin'

    written = bot.download_file_to('file.bin', destination, chunk_size=4)

    assert written == len(payload)
    assert destination.read_bytes() == payload
    assert response.closed is True

    response = FakeSyncResponse(payload)
    _install_sync(monkeypatch, response)
    assert b''.join(bot.iter_download_file('file.bin', chunk_size=4)) == payload
    assert response.closed is True

    response = FakeSyncResponse(payload)
    _install_sync(monkeypatch, response)
    assert bot.download_file('file.bin') == payload


@pytest.mark.parametrize('use_pathlib', [False, True])
def test_async_download_file_to_path_streams_chunks(
        monkeypatch, tmp_path, use_pathlib):
    payload = b'abcdefghijklmno'
    response = FakeAsyncResponse(payload)
    session = _install_async(monkeypatch, response)
    destination = tmp_path / 'file.bin'
    if not use_pathlib:
        destination = str(destination)

    async def run():
        return await asyncio_helper.download_file_to(
            '1:fake', 'photos/file.bin', destination, chunk_size=4
        )

    written = asyncio.run(run())

    assert written == len(payload)
    assert Path(destination).read_bytes() == payload
    assert response.content.iter_chunked_calls == [4]
    assert response.closed is True
    assert response.read_called is False
    assert session.closed is False
    url, kwargs = session.calls[0]
    assert url.endswith('/file/bot1:fake/photos/file.bin')
    assert kwargs['proxy'] == asyncio_helper.proxy


def test_async_download_file_to_file_like_object(monkeypatch):
    payload = b'0123456789abcdef'
    response = FakeAsyncResponse(payload)
    _install_async(monkeypatch, response)
    destination = io.BytesIO()

    written = asyncio.run(
        asyncio_helper.download_file_to('1:fake', 'file.bin', destination, chunk_size=5)
    )

    assert written == len(payload)
    assert destination.getvalue() == payload
    assert response.content.iter_chunked_calls == [5]
    assert response.closed is True


@pytest.mark.parametrize('status', [404, 500])
def test_async_download_file_to_http_error(monkeypatch, tmp_path, status):
    response = FakeAsyncResponse(b'error', status=status, reason='Error')
    _install_async(monkeypatch, response)
    destination = tmp_path / 'file.bin'
    destination.write_bytes(b'unchanged')
    missing_destination = tmp_path / 'missing.bin'

    async def run(destination_path):
        await asyncio_helper.download_file_to(
            '1:fake', 'missing.bin', destination_path
        )

    with pytest.raises(asyncio_helper.ApiHTTPException) as exc_info:
        asyncio.run(run(destination))

    assert exc_info.value.result is response
    assert response.closed is True
    assert destination.read_bytes() == b'unchanged'

    with pytest.raises(asyncio_helper.ApiHTTPException):
        asyncio.run(run(missing_destination))
    assert not missing_destination.exists()


def test_async_download_file_to_rejects_invalid_chunk_size(monkeypatch):
    response = FakeAsyncResponse(b'data')
    session = _install_async(monkeypatch, response)

    async def run():
        await asyncio_helper.download_file_to(
            '1:fake', 'file.bin', io.BytesIO(), chunk_size=-1
        )

    with pytest.raises(ValueError):
        asyncio.run(run())

    assert session.calls == []


def test_async_download_file_to_empty_response_creates_empty_file(
        monkeypatch, tmp_path):
    response = FakeAsyncResponse(b'')
    _install_async(monkeypatch, response)
    destination = tmp_path / 'empty.bin'

    async def run():
        return await asyncio_helper.download_file_to(
            '1:fake', 'empty.bin', destination
        )

    assert asyncio.run(run()) == 0
    assert destination.exists()
    assert destination.read_bytes() == b''
    assert response.closed is True


def test_async_download_file_to_error_before_first_chunk_keeps_destination(
        monkeypatch, tmp_path):
    response = FakeAsyncResponse(b'abcdef', error_after=0)
    _install_async(monkeypatch, response)
    destination = tmp_path / 'file.bin'
    destination.write_bytes(b'unchanged')
    missing_destination = tmp_path / 'missing.bin'

    async def run(destination_path):
        await asyncio_helper.download_file_to(
            '1:fake', 'file.bin', destination_path
        )

    with pytest.raises(ConnectionError):
        asyncio.run(run(destination))

    assert destination.read_bytes() == b'unchanged'

    with pytest.raises(ConnectionError):
        asyncio.run(run(missing_destination))

    assert not missing_destination.exists()
    assert response.closed is True


def test_async_download_file_to_mid_stream_error_removes_partial_file(
        monkeypatch, tmp_path):
    response = FakeAsyncResponse(b'abcdefghij', error_after=1)
    _install_async(monkeypatch, response)
    destination = tmp_path / 'file.bin'
    destination.write_bytes(b'old content')

    async def run():
        await asyncio_helper.download_file_to(
            '1:fake', 'file.bin', destination, chunk_size=3
        )

    with pytest.raises(ConnectionError):
        asyncio.run(run())

    assert not destination.exists()
    assert response.closed is True


def test_async_iter_download_file_rejects_invalid_chunk_size(monkeypatch):
    response = FakeAsyncResponse(b'data')
    session = _install_async(monkeypatch, response)

    async def run():
        async for _ in asyncio_helper.iter_download_file(
                '1:fake', 'file.bin', chunk_size=0):
            pass

    with pytest.raises(ValueError):
        asyncio.run(run())

    assert session.calls == []


def test_async_iter_download_file_closes_response_on_stream_error(monkeypatch):
    response = FakeAsyncResponse(b'abcdefghij', error_after=1)
    _install_async(monkeypatch, response)

    async def run():
        generator = asyncio_helper.iter_download_file(
            '1:fake', 'file.bin', chunk_size=3
        )
        assert await generator.__anext__() == b'abc'
        with pytest.raises(ConnectionError):
            await generator.__anext__()
        assert response.closed is True

    asyncio.run(run())


def test_async_iter_download_file_yields_chunks_and_closes_early(monkeypatch):
    payload = b'abcdefghij'
    first_response = FakeAsyncResponse(payload)
    _install_async(monkeypatch, first_response)

    async def run():
        generator = asyncio_helper.iter_download_file(
            '1:fake', 'file.bin', chunk_size=3
        )
        first = await generator.__anext__()
        assert first == b'abc'
        await generator.aclose()
        assert first_response.closed is True

        response = FakeAsyncResponse(payload)
        _install_async(monkeypatch, response)
        chunks = []
        async for chunk in asyncio_helper.iter_download_file(
                '1:fake', 'file.bin', chunk_size=3):
            chunks.append(chunk)
        assert chunks == [b'abc', b'def', b'ghi', b'j']
        assert b''.join(chunks) == payload
        assert response.closed is True

    asyncio.run(run())


def test_async_iter_download_file_http_error(monkeypatch):
    response = FakeAsyncResponse(b'error', status=404, reason='Not Found')
    _install_async(monkeypatch, response)

    async def run():
        async for _ in asyncio_helper.iter_download_file('1:fake', 'missing.bin'):
            pass

    with pytest.raises(asyncio_helper.ApiHTTPException):
        asyncio.run(run())

    assert response.closed is True


def test_async_download_file_remains_unchanged(monkeypatch):
    payload = b'legacy-bytes'
    response = FakeAsyncResponse(payload)
    session = _install_async(monkeypatch, response)

    result = asyncio.run(asyncio_helper.download_file('1:fake', 'file.bin'))

    assert result == payload
    assert isinstance(result, bytes)
    url, kwargs = session.calls[0]
    assert url.endswith('/file/bot1:fake/file.bin')
    assert 'stream' not in kwargs
    assert response.read_called is True
    assert response.content.iter_chunked_calls == []


def test_async_telebot_streaming_methods(monkeypatch, tmp_path):
    payload = b'async-telebot-stream'
    response = FakeAsyncResponse(payload)
    _install_async(monkeypatch, response)
    bot = AsyncTeleBot('1:fake', validate_token=False)
    destination = tmp_path / 'out.bin'

    async def run():
        written = await bot.download_file_to('file.bin', destination, chunk_size=4)
        assert written == len(payload)
        assert destination.read_bytes() == payload
        assert response.closed is True

        response_nonlocal[0] = FakeAsyncResponse(payload)
        _install_async(monkeypatch, response_nonlocal[0])
        chunks = []
        async for chunk in bot.iter_download_file('file.bin', chunk_size=4):
            chunks.append(chunk)
        assert b''.join(chunks) == payload
        assert response_nonlocal[0].closed is True

        response_nonlocal[0] = FakeAsyncResponse(payload)
        _install_async(monkeypatch, response_nonlocal[0])
        assert await bot.download_file('file.bin') == payload

    response_nonlocal = [None]
    asyncio.run(run())
