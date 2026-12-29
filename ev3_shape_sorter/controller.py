"""
controller.py — RobotController: главный контроллер робота (PC-сторона).

Связывает зрение (Detector + OpenCV на PC) с движением (EV3Client → TCP →
CommandServer → Movement на EV3). PC «видит» поле и фигуры, EV3 «едет».

Навигация замкнута по ArUco-маркеру робота (ID 1): по кадру сверху
вычисляется курс робота и направление на цель, робот доворачивается
и едет нужное расстояние (px → мм через калибровку MM_PER_PX).

Каждая команда EV3Client синхронна: ответ приходит после выполнения,
поэтому искусственные задержки не нужны.

Использование:
    from controller import RobotController

    robot = RobotController(ev3_host="192.168.1.100")
    robot.connect()
    robot.run()
"""

import json
import math

import cv2

from detector import Detector
from comm.client import EV3Client

# Маркер робота — ID 1 (см. detector.ROBOT_MARKER_ID)

# какой фигуре какой угол поля соответствует (подгони под свою задачу)
COLOR_TO_CORNER = {
    "red": "left_top",
    "green": "right_top",
    "blue": "left_bottom",
    "yellow": "right_bottom",
}

MM_PER_PX = 0.8            # калибровка: мм поля на пиксель кадра
FIELD_MARGIN_PX = 60       # отступ цели «угол» от края кадра
GRAB_OFFSET_MM = 80.0      # остановиться за столько мм до фигуры (захват)
BACK_OFF_MM = 150.0        # отъезд назад после отпускания фигуры
APPROACH_SPEED = 400       # deg/s при подъезде
SCAN_SPEED = 300           # deg/s при сканировании
SCAN_STEP_DEG = 45         # шаг поворота при поиске фигур/маркера
MAX_SCAN_STEPS = 8         # 8 * 45° = полный оборот, дальше — сдаёмся


class RobotController:
    """Главный контроллер: зрение (PC) + движение (EV3 по сети)."""

    def __init__(self, camera_index=0, ev3_host="192.168.1.100", ev3_port=8080):
        self.camera_index = camera_index
        self.cap = None
        self.detector = None
        self.ev3 = EV3Client(ev3_host, ev3_port)

    def connect(self):
        """Открыть камеру, создать Detector и подключиться к EV3."""
        self.cap = cv2.VideoCapture(self.camera_index)
        if not self.cap.isOpened():
            raise IOError("Не удалось открыть камеру {}".format(self.camera_index))

        frame = self._get_frame()
        if frame is None:
            raise IOError("Камера не отдала первый кадр")
        self.detector = Detector(frame)

        self.ev3.connect()
        print("Камера и EV3 подключены")

    def disconnect(self):
        """Закрыть камеру и отключиться от EV3."""
        if self.cap:
            self.cap.release()
        self.ev3.disconnect()
        print("Отключено")

    def _get_frame(self):
        """Прочитать один кадр с камеры."""
        if self.cap is None:
            raise RuntimeError("Камера не открыта (вызови connect())")
        ret, frame = self.cap.read()
        if not ret:
            return None
        return frame

    def _detect_figs(self, frame):
        """Обновить кадр в Detector и вернуть список найденных фигур."""
        self.detector.img = frame
        self.detector.process()
        try:
            return json.loads(self.detector.JSONout)
        except (ValueError, TypeError):
            return []

    # ------------------------------------------------------------------
    # навигация по маркеру робота (ArUco ID 1)
    # ------------------------------------------------------------------
    @staticmethod
    def _normalize_angle(deg):
        """Привести угол к диапазону [-180, 180)."""
        return (deg + 180.0) % 360.0 - 180.0

    def _navigate_to(self, frame, target_xy, stop_before_mm=0.0):
        """Повернуться к цели и подъехать (по маркеру робота ID 1).

        Возвращает False, если маркер робота не виден в кадре.
        """
        self.detector.img = frame
        robot = Detector.find_robot(self.detector.detectAruco())
        if robot is None:
            return False

        rx, ry = robot["center"]
        tx, ty = target_xy
        dx, dy = tx - rx, ty - ry
        desired = math.degrees(math.atan2(dy, dx))
        turn = self._normalize_angle(desired - robot["angle"])
        distance = max(0.0, math.hypot(dx, dy) * MM_PER_PX - stop_before_mm)

        if abs(turn) > 1.0:
            self.ev3.rotate(turn, speed=SCAN_SPEED)
        if distance > 1.0:
            self.ev3.move(distance, speed=APPROACH_SPEED)
        return True

    def _navigate_with_scan(self, target_xy, stop_before_mm=0.0):
        """Как _navigate_to, но при потере маркера доворачивает робот.

        Не более MAX_SCAN_STEPS шагов (полный оборот). False — маркер
        так и не найден.
        """
        for _ in range(MAX_SCAN_STEPS + 1):
            frame = self._get_frame()
            if frame is None:
                return False
            if self._navigate_to(frame, target_xy, stop_before_mm):
                return True
            self.ev3.rotate(SCAN_STEP_DEG, speed=SCAN_SPEED)
        return False

    @staticmethod
    def _corner_xy(frame, corner):
        """Пиксельные координаты угла поля (с отступом от края кадра)."""
        h, w = frame.shape[:2]
        m = FIELD_MARGIN_PX
        return {
            "left_top": (m, m),
            "right_top": (w - m, m),
            "left_bottom": (m, h - m),
            "right_bottom": (w - m, h - m),
        }[corner]

    # ------------------------------------------------------------------
    # основной цикл
    # ------------------------------------------------------------------
    def run(self):
        """Сканирование → подъезд → захват → угол по цвету → повтор."""
        print("Запуск основного цикла...")
        empty_scans = 0

        while True:
            frame = self._get_frame()
            if frame is None:
                print("Камера перестала отдавать кадры. Останов.")
                break

            figs = self._detect_figs(frame)
            if not figs:
                empty_scans += 1
                if empty_scans > MAX_SCAN_STEPS:
                    print("Фигур больше нет. Работа завершена.")
                    break
                self.ev3.rotate(SCAN_STEP_DEG, speed=SCAN_SPEED)
                continue
            empty_scans = 0

            target = figs[0]
            color = target.get("color")
            shape = target.get("shape")
            corner = COLOR_TO_CORNER.get(color, "left_top")
            print("Обнаружил: {} {}. Угол: {}".format(color, shape, corner))

            # подъезд к фигуре (остановиться за GRAB_OFFSET_MM до неё)
            if not self._navigate_with_scan((target["x"], target["y"]),
                                            stop_before_mm=GRAB_OFFSET_MM):
                print("Маркер робота (ID 1) не найден. Останов.")
                break
            self.ev3.grab()

            # относим в угол по цвету
            frame = self._get_frame()
            if frame is None:
                break
            if not self._navigate_with_scan(self._corner_xy(frame, corner)):
                print("Маркер робота (ID 1) потерян по пути к углу. Останов.")
                self.ev3.release()
                break
            self.ev3.release()
            self.ev3.move(-BACK_OFF_MM, speed=APPROACH_SPEED)

        self.ev3.stop()
