"""
client.py — EV3Client: отправка команд роботу по TCP.

Запускается на PC (где работает OpenCV и логика принятия решений).
Открывает TCP-соединение с EV3 и отправляет команды, ожидая ответ.

Использование:
    from comm.client import EV3Client

    client = EV3Client("192.168.1.100")  # IP робота
    client.connect()
    client.move(distance=300, speed=400)
    client.grab()
    client.disconnect()
"""

import socket

from comm import protocol


class EV3Client:
    """TCP-клиент для отправки команд на EV3."""

    def __init__(self, host, port=8080, timeout=5.0):
        self.host = host
        self.port = port
        self.timeout = timeout
        self._sock = None

    def connect(self):
        """Установить TCP-соединение с EV3."""
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.settimeout(self.timeout)
        self._sock.connect((self.host, self.port))

    def disconnect(self):
        """Закрыть соединение."""
        if self._sock:
            self._sock.close()
            self._sock = None

    def _send(self, msg):
        """Отправить одно сообщение (JSON-строку + \\n)."""
        if self._sock is None:
            raise ConnectionError("соединение не установлено")
        line = protocol.encode(msg) + "\n"
        self._sock.sendall(line.encode("utf-8"))

    def _recv(self):
        """Прочитать одно сообщение (до '\\n')."""
        if self._sock is None:
            raise ConnectionError("соединение не установлено")
        buf = b""
        while True:
            chunk = self._sock.recv(1)
            if not chunk:
                raise ConnectionError("соединение закрыто")
            if chunk == b"\n":
                break
            buf += chunk
        return protocol.decode(buf.decode("utf-8"))

    def _call(self, cmd, params=None):
        """Отправить команду и дождаться ответа.

        Ответ приходит после выполнения команды на EV3, поэтому
        дополнительные задержки после вызова не нужны.
        """
        self._send(protocol.make_request(cmd, params))
        return self._recv()

    # ------------------------------------------------------------------
    # высокоуровневые команды (зеркалят API Movement)
    # ------------------------------------------------------------------
    def move(self, distance, speed=None):
        """Ехать distance мм вперёд/назад."""
        params = {"distance": distance}
        if speed is not None:
            params["speed"] = speed
        return self._call("move", params)

    def rotate(self, angle, speed=None):
        """Повернуться на angle градусов (знаковое: + — вправо)."""
        params = {"angle": angle}
        if speed is not None:
            params["speed"] = speed
        return self._call("rotate", params)

    def forward(self, speed=None):
        """Ехать вперёд (оба мотора вперёд)."""
        params = {}
        if speed is not None:
            params["speed"] = speed
        return self._call("forward", params)

    def backward(self, speed=None):
        """Ехать назад."""
        params = {}
        if speed is not None:
            params["speed"] = speed
        return self._call("backward", params)

    def turn_left(self, speed=None):
        """Поворот на месте влево."""
        params = {}
        if speed is not None:
            params["speed"] = speed
        return self._call("turn_left", params)

    def turn_right(self, speed=None):
        """Поворот на месте вправо."""
        params = {}
        if speed is not None:
            params["speed"] = speed
        return self._call("turn_right", params)

    def grab(self):
        """Закрыть граббер (схватить фигуру)."""
        return self._call("grab")

    def release(self):
        """Открыть граббер (отпустить фигуру)."""
        return self._call("release")

    def stop(self):
        """Остановить оба мотора (пассивный тормоз)."""
        return self._call("stop")

    def halt(self):
        """Активно удержать оба мотора на месте."""
        return self._call("halt")

    def move_to_corner(self, corner, speed=None):
        """Переместиться к углу поля."""
        params = {"corner": corner}
        if speed is not None:
            params["speed"] = speed
        return self._call("move_to_corner", params)