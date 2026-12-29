"""Интеграционные тесты: EV3Client (PC) <-> CommandServer (EV3) по TCP.

Movement подменён записывающим фейком; сервер — в отдельном потоке
на 127.0.0.1 с эфемерным портом.
"""

import threading
import time

import pytest


class RecordingMovement:
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        def record(*args):
            self.calls.append((name,) + args)
        return record


@pytest.fixture
def server_and_client(server_cls, client_cls):
    movement = RecordingMovement()
    server = server_cls(movement, host="127.0.0.1", port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    deadline = time.time() + 5
    port = 0
    while time.time() < deadline:
        sock = server._sock
        if sock is not None:
            port = sock.getsockname()[1]
            if port:
                break
        time.sleep(0.01)
    assert port, "сервер не поднялся"

    client = client_cls("127.0.0.1", port=port, timeout=5.0)
    client.connect()
    yield server, client, movement
    client.disconnect()
    server.stop()
    thread.join(timeout=5)


def test_move(server_and_client):
    _, client, movement = server_and_client
    resp = client.move(distance=300, speed=400)
    assert resp == {"status": "ok"}
    assert movement.calls == [("move", 300, 400)]


def test_rotate(server_and_client):
    _, client, movement = server_and_client
    assert client.rotate(-90)["status"] == "ok"
    assert movement.calls == [("rotate", -90, None)]


def test_all_simple_commands(server_and_client):
    _, client, movement = server_and_client
    for name in ("forward", "backward", "turn_left", "turn_right",
                 "grab", "release", "stop", "halt"):
        assert getattr(client, name)()["status"] == "ok"
    assert [c[0] for c in movement.calls] == [
        "forward", "backward", "turn_left", "turn_right",
        "grab", "release", "stop", "halt"]


def test_move_to_corner(server_and_client):
    _, client, movement = server_and_client
    assert client.move_to_corner("left_top", speed=350)["status"] == "ok"
    assert movement.calls == [("move_to_corner", "left_top", 350)]


def test_unknown_command(server_and_client):
    _, client, _ = server_and_client
    resp = client._call("fly")
    assert resp["status"] == "error"
    assert "unknown command" in resp["error"]


def test_missing_required_param(server_and_client):
    _, client, movement = server_and_client
    resp = client._call("move", {})
    assert resp["status"] == "error"
    assert "distance" in resp["error"]
    resp = client._call("rotate", {})
    assert resp["status"] == "error"
    resp = client._call("move_to_corner", {})
    assert resp["status"] == "error"
    assert movement.calls == []


def test_movement_exception_becomes_error(server_and_client):
    _, client, movement = server_and_client

    def boom(*args):
        raise RuntimeError("motor stuck")
    movement.move = boom
    resp = client.move(100)
    assert resp == {"status": "error", "error": "motor stuck"}


def test_invalid_json_keeps_connection(server_and_client):
    _, client, _ = server_and_client
    client._sock.sendall(b"{not json\n")
    resp = client._recv()
    assert resp["status"] == "error"
    assert "JSON" in resp["error"]
    # соединение живо — следующая команда работает
    assert client.stop()["status"] == "ok"


def test_several_commands_one_connection(server_and_client):
    _, client, movement = server_and_client
    for i in range(5):
        assert client.move(i * 10)["status"] == "ok"
    assert len(movement.calls) == 5
