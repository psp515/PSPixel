import asyncio
import importlib.util
import pathlib
import ssl
import sys
import types

import pytest

import tls_reserve
from logger.logger import Logger
from state import StateManager

ROOT = pathlib.Path(__file__).resolve().parents[2]
CONNACK = b"\x20\x02\x00\x00"
ENOMEM = 12


class FakeRawSocket:
    opened = []

    def __init__(self, *args):
        self.closed = False
        self.incoming = bytearray(CONNACK)
        FakeRawSocket.opened.append(self)

    def setblocking(self, value):
        pass

    def connect(self, addr):
        pass

    def write(self, data):
        self._check_open()
        return len(data)

    def readinto(self, buffer, size):
        self._check_open()
        if not self.incoming:
            return None
        count = min(size, len(self.incoming))
        buffer[:count] = self.incoming[:count]
        del self.incoming[:count]
        return count

    def read(self, size):
        self._check_open()
        return None

    def close(self):
        self.closed = True

    def _check_open(self):
        if self.closed:
            raise OSError(9)


class FakeRadio:
    def active(self, value=None):
        return True

    def isconnected(self):
        return True

    def disconnect(self):
        pass


def _load(name, path, monkeypatch):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, name, module)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def mqtt(monkeypatch):
    """channels.mqtt loaded on top of the real vendored mqtt_as, with fast sleeps."""
    micropython_stub = types.ModuleType("micropython")
    micropython_stub.const = lambda value: value
    monkeypatch.setitem(sys.modules, "micropython", micropython_stub)
    mqtt_as = _load("mqtt_as", ROOT / "lib" / "mqtt_as.py", monkeypatch)
    module = _load("mqtt_with_real_client", ROOT / "src" / "channels" / "mqtt.py", monkeypatch)

    FakeRawSocket.opened = []
    monkeypatch.setattr(
        mqtt_as,
        "socket",
        types.SimpleNamespace(
            socket=FakeRawSocket,
            getaddrinfo=lambda host, port: [(None, None, None, None, ("10.0.0.1", port))],
        ),
    )
    monkeypatch.setattr(
        mqtt_as,
        "memoryview",
        lambda data: memoryview(data.encode() if isinstance(data, str) else data),
        raising=False,
    )
    monkeypatch.setattr(mqtt_as.network, "WLAN", lambda interface: FakeRadio())
    real_sleep = asyncio.sleep
    monkeypatch.setattr(asyncio, "sleep", lambda seconds: real_sleep(min(seconds, 0.001)))
    return module


@pytest.fixture(autouse=True)
def held_reserve():
    tls_reserve.reserve()
    yield
    tls_reserve.release()


def held():
    return tls_reserve._block is not None


def make_channel(module, **mqtt_config):
    state = StateManager(
        {
            "mqtt": {"enabled": True, "server": "broker.local", "ssl": True, **mqtt_config},
            "network": {"wifi": {"ssid": "home"}},
        }
    )
    return module.MqttChannel(state, Logger(state))


def patch_handshake(monkeypatch, results=()):
    """Records whether the block was held at each handshake; `results` are errors to raise, in order."""
    held_at_handshake = []
    pending = list(results)

    def wrap_socket(sock, **kwargs):
        held_at_handshake.append(held())
        error = pending.pop(0) if pending else None
        if error:
            raise error
        return sock

    monkeypatch.setattr(ssl, "wrap_socket", wrap_socket, raising=False)
    return held_at_handshake


async def wait_until(condition):
    for _ in range(2000):
        if condition():
            return
        await asyncio.sleep(0.001)
    raise AssertionError("condition not reached")


def open_sockets():
    return [sock for sock in FakeRawSocket.opened if not sock.closed]


def test_block_is_free_during_handshake_and_while_connected(mqtt, monkeypatch):
    held_at_handshake = patch_handshake(monkeypatch)
    client = make_channel(mqtt)._build_client()

    asyncio.run(client.connect())

    assert held_at_handshake == [False]
    assert not held()


def test_failed_handshakes_close_sockets_and_take_block_back(mqtt, monkeypatch):
    held_at_handshake = patch_handshake(monkeypatch, [OSError(ENOMEM)] * 10)
    client = make_channel(mqtt)._build_client()

    async def run():
        for _ in range(10):
            with pytest.raises(OSError):
                await client.connect()
            assert held()
            assert open_sockets() == []

    asyncio.run(run())

    assert held_at_handshake == [False] * 10


def test_lost_connection_takes_block_back_and_frees_it_for_reconnect(mqtt, monkeypatch):
    held_at_handshake = patch_handshake(monkeypatch)
    client = make_channel(mqtt)._build_client()

    async def run():
        await client.connect()
        client._reconnect()
        await wait_until(held)
        assert open_sockets() == []
        await wait_until(client.isconnected)

    asyncio.run(run())

    assert held_at_handshake == [False, False]
    assert not held()
    assert len(open_sockets()) == 1


def test_closed_client_never_reconnects_or_takes_block_again(mqtt, monkeypatch):
    patch_handshake(monkeypatch)
    channel = make_channel(mqtt)

    async def run():
        channel._client = channel._build_client()
        await channel._client.connect()
        await channel._teardown()
        assert held()
        tls_reserve.release()
        await asyncio.sleep(0.001)
        for _ in range(100):
            await asyncio.sleep(0.001)

    asyncio.run(run())

    assert len(FakeRawSocket.opened) == 1
    assert open_sockets() == []
    assert not held()


def test_plain_connection_never_touches_block(mqtt):
    client = make_channel(mqtt, ssl=False)._build_client()
    tls_reserve.release()

    async def run():
        await client.connect()
        client._close()

    asyncio.run(run())

    assert not held()


@pytest.mark.parametrize("config", [{"ssl": False}, {"enabled": False}, {"server": ""}])
def test_session_without_tls_gives_block_back(mqtt, monkeypatch, config):
    channel = make_channel(mqtt, **config)
    channel._running = True

    async def run():
        session = asyncio.create_task(channel._session())
        await asyncio.sleep(0.001)
        assert not held()
        channel._request_session_restart()
        await session

    asyncio.run(run())


def test_session_with_tls_keeps_block_while_waiting_for_wifi(mqtt):
    channel = make_channel(mqtt)
    channel._running = True

    async def run():
        session = asyncio.create_task(channel._session())
        await asyncio.sleep(0.001)
        assert held()
        channel._request_session_restart()
        await session

    asyncio.run(run())
