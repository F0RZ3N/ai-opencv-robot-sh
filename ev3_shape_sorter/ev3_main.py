"""
ev3_main.py — точка входа на EV3: запуск CommandServer.

Запускается на самом EV3 (MicroPython + pybricks).
Создаёт Movement и запускает TCP-сервер для приёма команд с PC.

Использование (на EV3):
    python3 ev3_main.py
"""

from movement import Movement
from comm.server import CommandServer


def main():
    """Создать Movement и запустить сервер команд."""
    movement = Movement()
    server = CommandServer(movement)
    server.serve_forever()


if __name__ == "__main__":
    main()