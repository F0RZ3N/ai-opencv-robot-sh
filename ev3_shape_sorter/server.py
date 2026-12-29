"""
server.py — CommandServer: приём и выполнение команд на EV3.

Запускается на самом EV3 (MicroPython + pybricks).
Слушает TCP-порт, принимает JSON-команды и выполняет их через Movement.

Использование (на EV3):
    from comm.server import CommandServer
    from movement import Movement

    server = CommandServer(Movement())
    server.serve_forever()
"""

import socket

from comm import protocol


class CommandServer:
    """TCP-сервер: принимает команды и выполняет их через Movement."""

    def __init__(self, movement, host="0.0.0.0", port=8080):
        self.movement = movement
        self.host = host
        self.port = port
        self._running = False
        self._sock = None

    def _send(self, sock, msg):
        """Отправить одно сообщение (JSON-строку + \\n)."""
        line = protocol.encode(msg) + "\n"
        sock.sendall(line.encode("utf-8"))

    def _recv(self, sock):
        """Прочитать одно сообщение (до '\\n'). None — соединение закрыто."""
        buf = b""
        while True:
            chunk = sock.recv(1)
            if not chunk:
                return None
            if chunk == b"\n":
                break
            buf += chunk
        return protocol.decode(buf.decode("utf-8"))

    def _handle(self, cmd, params):
        """Выполнить одну команду и вернуть ответ (ok/error)."""
        try:
            if cmd == "move":
                distance = params.get("distance")
                if distance is None:
                    return protocol.make_response("error", error="move: missing 'distance'")
                self.movement.move(distance, params.get("speed"))
            elif cmd == "rotate":
                angle = params.get("angle")
                if angle is None:
                    return protocol.make_response("error", error="rotate: missing 'angle'")
                self.movement.rotate(angle, params.get("speed"))
            elif cmd == "forward":
                self.movement.forward(params.get("speed"))
            elif cmd == "backward":
                self.movement.backward(params.get("speed"))
            elif cmd == "turn_left":
                self.movement.turn_left(params.get("speed"))
            elif cmd == "turn_right":
                self.movement.turn_right(params.get("speed"))
            elif cmd == "grab":
                self.movement.grab()
            elif cmd == "release":
                self.movement.release()
            elif cmd == "stop":
                self.movement.stop()
            elif cmd == "halt":
                self.movement.halt()
            elif cmd == "move_to_corner":
                corner = params.get("corner")
                if corner is None:
                    return protocol.make_response("error", error="move_to_corner: missing 'corner'")
                self.movement.move_to_corner(corner, params.get("speed"))
            else:
                return protocol.make_response("error", error="unknown command: {}".format(cmd))
            return protocol.make_response("ok")
        except Exception as e:
            return protocol.make_response("error", error=str(e))

    def serve_forever(self):
        """Слушать порт, выполнять команды, пока сервер работает."""
        self._running = True
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._sock.bind((self.host, self.port))
        self._sock.listen(5)
        print("Сервер запущен, ждём подключения...")

        while self._running:
            try:
                client, addr = self._sock.accept()
            except OSError:
                break
            print("Подключение: {}".format(addr))
            try:
                while self._running:
                    try:
                        msg = self._recv(client)
                    except ValueError:
                        # битый JSON — отвечаем ошибкой, соединение живёт
                        self._send(client, protocol.make_response("error", error="invalid JSON"))
                        continue
                    if msg is None:
                        break
                    cmd = msg.get("cmd", "")
                    params = msg.get("params", {})
                    result = self._handle(cmd, params)
                    self._send(client, result)
            except OSError:
                pass
            finally:
                client.close()

        self._sock.close()

    def stop(self):
        """Остановить сервер."""
        self._running = False
        if self._sock:
            self._sock.close()
