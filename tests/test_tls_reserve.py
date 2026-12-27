import builtins
import gc
import pathlib
import runpy
import sys

import pytest

import tls_reserve

ROOT = pathlib.Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def empty_reserve():
    tls_reserve.release()
    yield
    tls_reserve.release()


def test_reserve_holds_one_block_until_release():
    assert tls_reserve.reserve() is True
    block = tls_reserve._block
    assert len(block) == tls_reserve.SIZE

    assert tls_reserve.reserve() is True
    assert tls_reserve._block is block

    tls_reserve.release()
    assert tls_reserve._block is None


def test_reserve_returns_false_when_heap_has_no_room(monkeypatch):
    def no_room(size):
        raise MemoryError

    monkeypatch.setattr(tls_reserve, "bytearray", no_room, raising=False)

    assert tls_reserve.reserve() is False
    assert tls_reserve._block is None


def test_main_reserves_before_importing_application(monkeypatch):
    events = []
    real_import = builtins.__import__

    def recording_import(name, *args, **kwargs):
        if name == "application":
            events.append("import application")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(sys, "path", list(sys.path))
    monkeypatch.setattr(gc, "threshold", lambda value: None, raising=False)
    monkeypatch.setattr(tls_reserve, "reserve", lambda: events.append("reserve"))
    monkeypatch.setattr(builtins, "__import__", recording_import)

    runpy.run_path(str(ROOT / "main.py"), run_name="starter")

    assert events[:2] == ["reserve", "import application"]
