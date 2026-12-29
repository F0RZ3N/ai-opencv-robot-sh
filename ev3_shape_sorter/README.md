# ev3_shape_sorter

Робот LEGO EV3 собирает фигуры с поля и раскладывает их по углам по цвету.
Зрение — на PC (OpenCV), движение — на EV3 (pybricks), связь — TCP/JSON.

**Маркер робота — ArUco ID 1** (словарь `DICT_4X4_50`). По нему PC видит
позицию и курс робота на кадре сверху и замыкает навигацию.

## Архитектура

```
PC                                   EV3 (MicroPython + pybricks)
┌─────────────────────────────┐      ┌──────────────────────────────┐
│ камера → Detector           │ TCP  │ CommandServer (comm/server)  │
│  ├ ArUco: робот = ID 1      │─────▶│  └ JSON-команды по строкам   │
│  └ фигуры: цвет + форма     │      │ Movement (pybricks)          │
│ RobotController (controller)│◀─────│  ├ моторы B/C — шасси (tank) │
│  └ EV3Client (comm/client)  │ ok   │  └ мотор A — граббер         │
└─────────────────────────────┘      └──────────────────────────────┘
```

Цикл: найти фигуру → повернуться к ней по маркеру ID 1 → подъехать →
схватить → отвезти в угол по цвету → отпустить → повтор.

| Цвет    | Угол поля      |
|---------|----------------|
| red     | left_top       |
| green   | right_top      |
| blue    | left_bottom    |
| yellow  | right_bottom   |

## Структура

```
pc/                  — запускается на компьютере
  main.py            — отладка зрения: окна ArUco + Mask, q — выход
  controller.py      — RobotController: главный цикл сортировки
  detector.py        — Detector: ArUco (робот ID 1) + фигуры (цвет/форма)
  make_marker.py     — генерация маркера для печати
  comm/client.py     — EV3Client: TCP-клиент команд
  comm/protocol.py   — общий формат сообщений (копия для EV3!)
ev3/                 — копируется на EV3 (pybricks MicroPython)
  ev3_main.py        — точка входа: Movement + CommandServer
  movement.py        — шасси и граббер, move_to_corner
  comm/server.py     — TCP-сервер команд
  comm/protocol.py   — идентичная копия pc/comm/protocol.py
legacy/robot_main.py — старый черновик «всё в одном», не используется
tests/               — pytest: протокол, движение, TCP, зрение, контроллер
```

## Запуск

**PC** (Python 3.9+):

```bash
pip install -r requirements.txt
cd pc
python3 make_marker.py        # напечатать robot_marker_1.png, наклеить на робота
python3 main.py               # проверить зрение: маркер ID 1 подсвечен зелёным
python3 -c "from controller import RobotController; r = RobotController(ev3_host='IP_РОБОТА'); r.connect(); r.run()"
```

**EV3** (ev3dev / pybricks-micropython): скопировать папку `ev3/` на робота,
подключить моторы (B — левый, C — правый, A — граббер), затем:

```bash
python3 ev3_main.py
```

## Калибровка

- `pc/controller.py`: `MM_PER_PX` (мм поля на пиксель кадра),
  `GRAB_OFFSET_MM`, `COLOR_TO_CORNER`, `FIELD_MARGIN_PX`.
- `ev3/movement.py`: `WHEEL_DIAMETER`, `TRACK_WIDTH`, `FIELD_CORNERS`
  (координаты углов в мм от центра поля — для `move_to_corner` без маркера).
- Камера должна видеть всё поле сверху, маркер ID 1 — на корпусе робота.

Соглашение об углах: 0° — вправо (+X кадра), плюс — по часовой стрелке
(вид сверху); `rotate(+angle)` — поворот робота вправо. Курс маркера и
повороты робота используют одно соглашение.

## Протокол

Одна строка = один JSON, разделитель `\n`, порт 8080.

```
PC → EV3: {"cmd": "move", "params": {"distance": 300, "speed": 400}}
EV3 → PC: {"status": "ok"}  /  {"status": "error", "error": "..."}
```

Команды: `move`, `rotate`, `forward`, `backward`, `turn_left`,
`turn_right`, `grab`, `release`, `stop`, `halt`, `move_to_corner`.
Ответ приходит **после выполнения** команды — задержки на PC не нужны.

## Тесты

```bash
pip install pytest opencv-python-headless numpy   # headless достаточно для тестов
python3 -m pytest tests/ -v
```

53 теста: математика движения и знаки (фейковый pybricks), живой
TCP-обмен client↔server на localhost, детекция фигур и маркера ID 1 на
синтетических изображениях, полный цикл контроллера с фейками.

## Что доделано в этой ревизии

- `detector.py` написан (в присланных файлах отсутствовал): HSV-сегментация
  цветов, классификация форм, ArUco с выделением робота по ID 1.
- Навигация замкнута по маркеру ID 1: поворот к цели + проезд с учётом
  курса робота (`controller.py`), угол выбирается по цвету фигуры.
- `movement.py`: моторы стартуют одновременно (`wait=False` у первого) —
  раньше робот ехал дугой; знак `rotate(+)` исправлен на «вправо» по
  докстрингу; `move_to_corner` реализован через калибровку `FIELD_CORNERS`.
- `server.py`: убран лишний импорт pybricks (ломал запуск вне EV3),
  валидация параметров, битый JSON больше не рвёт соединение; client и
  server используют общий `comm/protocol.py`.
- Цикл контроллера завершается, когда фигур не осталось, и останавливает
  моторы; добавлены генератор маркера и тесты.
