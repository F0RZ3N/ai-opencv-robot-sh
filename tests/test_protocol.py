"""Тесты общего протокола PC <-> EV3."""

import pytest

from conftest import pc_protocol, ev3_protocol, PC, EV3


def test_encode_decode_roundtrip(protocol):
    msg = {"cmd": "move", "params": {"distance": 30, "speed": 400}}
    assert protocol.decode(protocol.encode(msg)) == msg


def test_encode_unicode(protocol):
    line = protocol.encode({"error": "неизвестная команда"})
    assert "неизвестная" in line  # ensure_ascii=False


def test_decode_invalid_json(protocol):
    with pytest.raises(ValueError):
        protocol.decode("{битый json")


def test_make_request_defaults(protocol):
    assert protocol.make_request("grab") == {"cmd": "grab", "params": {}}


def test_make_request_params(protocol):
    req = protocol.make_request("move", {"distance": 100})
    assert req == {"cmd": "move", "params": {"distance": 100}}


def test_make_response_ok(protocol):
    assert protocol.make_response("ok") == {"status": "ok"}
    assert protocol.make_response("ok", result=42) == {"status": "ok", "result": 42}


def test_make_response_error(protocol):
    resp = protocol.make_response("error", error="boom")
    assert resp == {"status": "error", "error": "boom"}


def test_copies_identical():
    """Копии protocol.py на PC и EV3 должны совпадать байт в байт."""
    assert (PC / "comm" / "protocol.py").read_bytes() == \
           (EV3 / "comm" / "protocol.py").read_bytes()


def test_both_sides_interoperate():
    msg = {"cmd": "rotate", "params": {"angle": -90}}
    assert ev3_protocol.decode(pc_protocol.encode(msg)) == msg
    resp = {"status": "ok"}
    assert pc_protocol.decode(ev3_protocol.encode(resp)) == resp
