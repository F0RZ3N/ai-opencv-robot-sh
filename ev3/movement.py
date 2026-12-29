"""movement.py — управление роботом на pybricks.

Аппаратная конфигурация:
    Port B — левый мотор (движение)
    Port C — правый мотор (движение)
    Port A — граббер (захват/отпускание фигуры)

Робот — дифференциальный привод (tank): два независимых мотора колёс.
Класс Movement даёт низкоуровневые примитивы движения и граббера,
которые комбинируются с Detector (положение робота по ArUco ID 1,
позиции фигур по цвету/форме) для задачи «нашёл → подъехал → схватил →
отнёс в угол».

Соглашение о знаках:
    move(+distance) — вперёд, move(-distance) — назад.
    rotate(+angle) — поворот вправо (по часовой стрелке, вид сверху),
    rotate(-angle) — влево. Совпадает с углом курса ArUco-маркера
    в detector.py (кадр сверху, Y вниз).
"""

import math
from pybricks.ev3devices import Motor
from pybricks.parameters import Port, Stop, Direction


class Movement:
    """Differential-drive robot over pybricks motors.

    Two drive motors (left: Port B, right: Port C) and a grabber
    (Port A). Provides tank-style movement primitives and grabber
    control, to be combined with the Detector for shape-sorting tasks.
    """

    # калибровка — подгони под свой робот
    WHEEL_DIAMETER = 56.0   # мм; диаметр колеса
    TRACK_WIDTH = 112.0     # мм; расстояние между осями колёс

    # скорости (deg/s)
    DEFAULT_SPEED = 500
    TURN_SPEED = 300
    GRABBER_SPEED = 300

    # Углы поля в мм относительно центра (робот стартует в центре,
    # смотрит «вперёд» = +Y). X — вправо, Y — вперёд. Подгони под поле.
    FIELD_CORNERS = {
        "left_top": (-250.0, 250.0),
        "right_top": (250.0, 250.0),
        "left_bottom": (-250.0, -250.0),
        "right_bottom": (250.0, -250.0),
    }

    def __init__(self):
        # Direction: правый мотор зеркален, чтобы положительные скорости
        # обоих моторов двигали робота вперёд.
        self.left = Motor(Port.B, Direction.CLOCKWISE)
        self.right = Motor(Port.C, Direction.COUNTERCLOCKWISE)
        self.grabber = Motor(Port.A)

    # ------------------------------------------------------------------
    # низкоуровневое управление (tank)
    # ------------------------------------------------------------------
    def _drive(self, left_speed, right_speed):
        """Установить скорости левого и правого моторов (deg/s)."""
        self.left.run(left_speed)
        self.right.run(right_speed)

    def stop(self):
        """Остановить оба мотора (пассивный тормоз)."""
        self.left.stop()
        self.right.stop()

    def halt(self):
        """Активно удержать оба мотора на месте."""
        self.left.hold()
        self.right.hold()

    # ------------------------------------------------------------------
    # примитивы движения
    # ------------------------------------------------------------------
    def forward(self, speed=None):
        """Ехать вперёд (оба мотора вперёд)."""
        self._drive(speed or self.DEFAULT_SPEED, speed or self.DEFAULT_SPEED)

    def backward(self, speed=None):
        """Ехать назад."""
        speed = speed or self.DEFAULT_SPEED
        self._drive(-speed, -speed)

    def turn_left(self, speed=None):
        """Поворот на месте влево (левое назад, правое вперёд)."""
        speed = speed or self.TURN_SPEED
        self._drive(-speed, speed)

    def turn_right(self, speed=None):
        """Поворот на месте вправо."""
        speed = speed or self.TURN_SPEED
        self._drive(speed, -speed)

    # ------------------------------------------------------------------
    # движение на расстояние / угол
    # ------------------------------------------------------------------
    def _motor_angle_for_distance(self, distance):
        """Сколько градусов провернётся колесо, чтобы пройти distance мм."""
        return distance / (math.pi * self.WHEEL_DIAMETER) * 360.0

    def move(self, distance, speed=None):
        """Проехать distance мм вперёд/назад (знаковое).

        Оба мотора стартуют одновременно (wait=False у первого),
        иначе робот едет дугой: сначала одно колесо, потом другое.
        """
        if distance == 0:
            return
        speed = speed or self.DEFAULT_SPEED
        angle = abs(self._motor_angle_for_distance(distance))
        signed_speed = speed if distance > 0 else -speed
        self.left.run_angle(signed_speed, angle, then=Stop.HOLD, wait=False)
        self.right.run_angle(signed_speed, angle, then=Stop.HOLD, wait=True)

    def _motor_angle_for_rotation(self, angle):
        """Сколько градусов провернётся колесо, чтобы повернуть корпус на angle°.

        Поворот на месте на угол angle (градусы): каждое колесо
        проезжает дугу (TRACK_WIDTH / 2) * angle(рад).
        В градусах вращения колеса: дуга / (pi * WHEEL_DIAMETER) * 360,
        что упрощается до angle * TRACK_WIDTH / WHEEL_DIAMETER.
        """
        return angle * self.TRACK_WIDTH / self.WHEEL_DIAMETER

    def rotate(self, angle, speed=None):
        """Повернуться на месте на angle градусов (знаковое: + — вправо).

        Вправо: левое колесо вперёд, правое назад. Оба мотора
        стартуют одновременно.
        """
        if angle == 0:
            return
        speed = speed or self.TURN_SPEED
        motor_angle = abs(self._motor_angle_for_rotation(angle))
        signed_speed = speed if angle > 0 else -speed
        self.left.run_angle(signed_speed, motor_angle, then=Stop.HOLD, wait=False)
        self.right.run_angle(-signed_speed, motor_angle, then=Stop.HOLD, wait=True)

    # ------------------------------------------------------------------
    # граббер
    # ------------------------------------------------------------------
    def grab(self):
        """Закрыть граббер (схватить фигуру).

        Крутим до стопора (фигура схвачена), затем держим.
        """
        self.grabber.run_until_stalled(-self.GRABBER_SPEED, then=Stop.HOLD, duty_limit=50)

    def release(self):
        """Открыть граббер (отпустить фигуру)."""
        self.grabber.run_until_stalled(self.GRABBER_SPEED, then=Stop.HOLD, duty_limit=50)

    # ------------------------------------------------------------------
    # высокоуровневые команды (для координации с Detector)
    # ------------------------------------------------------------------
    def approach(self, speed=None):
        """Подъехать вперёд (используется, когда фигура найдена впереди)."""
        self.forward(speed)

    def back_away(self, speed=None):
        """Отъехать назад."""
        self.backward(speed)

    def move_to_corner(self, corner, speed=None):
        """Переместиться к углу поля из центра (открытая петля).

        corner: "left_top", "left_bottom", "right_bottom", "right_top".
        Робот считается стоящим в центре поля, курсом «вперёд» (+Y).
        Координаты углов — FIELD_CORNERS (мм, калибруются под поле).
        Для точной навигации из произвольной точки используй позу
        робота с ArUco-маркера ID 1 на PC-стороне (controller.py).
        """
        if corner not in self.FIELD_CORNERS:
            raise ValueError("unknown corner: {}".format(corner))
        x, y = self.FIELD_CORNERS[corner]
        # курс на угол: 0° — вперёд (+Y), + по часовой (вправо, +X)
        heading = math.degrees(math.atan2(x, y))
        distance = math.hypot(x, y)
        self.rotate(heading, speed=speed)
        self.move(distance, speed=speed)
