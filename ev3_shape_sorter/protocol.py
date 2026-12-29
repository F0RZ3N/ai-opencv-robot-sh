"""
protocol.py — общий формат сообщений для обмена PC <-> EV3.

Используется обеими сторонами (client и server). Копии файла в
pc/comm/ и ev3/comm/ должны быть идентичны.
Формат: одна строка = одна JSON-команда, разделитель — '\\n'.

Запрос (PC -> EV3):
    {"cmd": "move", "params": {"distance": 30, "speed": 400}}

Ответ (EV3 -> PC):
    {"status": "ok", "result": ...}
    {"status": "error", "error": "..."}
"""

import json


def encode(msg):
    """Кодирует сообщение в строку для передачи по сокету (без '\\n')."""
    return json.dumps(msg, ensure_ascii=False)


def decode(line):
    """Декодирует строку в сообщение. Бросает ValueError при битом JSON."""
    return json.loads(line)


def make_request(cmd, params=None):
    """Создаёт запрос (команду) для отправки на EV3."""
    return {"cmd": cmd, "params": params or {}}


def make_response(status, result=None, error=None):
    """Создаёт ответ (результат/ошибку) для отправки обратно."""
    resp = {"status": status}
    if error:
        resp["error"] = error
    if result is not None:
        resp["result"] = result
    return resp
