"""
Главная программа управления EV3-роботом для сбора фигур.

Архитектура:
- Камера (порт 0) → Detector → цвет/форма/позиция фигуры
- ArUco-маркеры на поле → детекция позиции робота
- Movement → управление шасси (моторы B/C) и граббером (порт A)

Цикл работы:
1. Сканирование поля (поиск фигур по цвету/форме)
2. Подъезд к фигуре (.face-ward, центрирование в кадре)
3. Захват граббером
4. Относ в угол поля (слева сверху, слева снизу, справа снизу, справа сверху)
5. Повтор
"""

import cv2
import time
from detector import Detector
from movement import Movement

# Конфигурация
CAMERA_INDEX = 0  # индекс камеры (0 — встроенная, 1 — USB)
ROI_WINDOW_SIZE = (640, 480)  # размер окна для выбора ROI
SCAN_SPEED = 300  # скорость поворота при сканировании
APPROACH_SPEED = 400  # скорость подъезда к фигуре
RETURN_SPEED = 350  # скорость движения к углу


class RobotController:
    """Контроллер робота: детекция + движение + захват."""

    def __init__(self):
        self.detector = Detector(CAMERA_INDEX)
        self.movement = Movement()
        self.cropRect = None  # область детекции (запрашивается 1 раз)

    def selectROI(self):
        """Запросить область детекции мышкой (1 раз при запуске)."""
        print("Выделите область на поле (перетащите мышь, ENTER — подтвердить, c — отмена)")
        # TODO: использовать detector._selectROI() или own implementation
        # пока захардкодим центральную область
        self.cropRect = (100, 100, 440, 280)
        print(f"Область детекции: {self.cropRect}")

    def scan_for_shapes(self):
        """Просканировать поле: поворот на месте, поиск фигур."""
        print("Сканирование поля...")
        self.movement.rotate(360, speed=SCAN_SPEED)  # полный оборот
        # TODO: вернуть False, если фигура не найдена
        return True

    def detect_figure(self):
        """Обнаружить фигуру в кадре (цвет + форма + позиция)."""
        # TODO: использовать detector.process() или detector.cropImage()
        # 반환: {'color': 'red', 'shape': 'square', 'x': ..., 'y': ...}
        pass

    def approach_figure(self):
        """Подъехать к фигуре (CentW → CentH →Forward)."""
        print("Подъезд к фигуре...")
        # TODO:
        # 1. Центрировать фигуру по горизонтали (поворот корпуса)
        # 2. Центрировать по вертикали (опустить/поднять камеру, если есть)
        # 3. Подъехать на расстояние ~30 см (Forward)
        self.movement.move(30, speed=APPROACH_SPEED)  # 30 см
        pass

    def grab_figure(self):
        """Схватить фигуру граббером."""
        print("Захват фигуры...")
        self.movement.grab()
        time.sleep(0.5)  # удержание
        pass

    def carry_to_corner(self, corner):
        """Отнести фигуру в угол поля."""
        # TODO:
        # 1. Развернуться на 180° (отъехать от фигуры)
        # 2. hareket в угол (спереди назад, т.к. фигура в граббере)
        # 3. Опустить граббер (освободить фигуру)
        # 4. Отъехать на 20 см назад
        pass

    def return_to_start(self):
        """Вернуться в исходную позицию (центральная точка поля)."""
        # TODO: движ back_to_center()
        pass

    def run(self):
        """Главный цикл: поиск → подъезд → захват → относ → повтор."""
        print("Запуск робота...")

        # 1. Запросить область детекции (1 раз)
        self.selectROI()

        while True:
            # 2. Сканирование: есть ли фигуры в Feld?
            if not self.scan_for_shapes():
                print("Фигуры не найдены. Возврат в стартовую позицию.")
                self.return_to_start()
                break

            # 3. Подъезд к фигуре
            self.approach_figure()

            # 4. Захват
            self.grab_figure()

            # 5. Относ в угол (TODO: определить угол по цвету/форме)
            corner = "left_top"  # TODO: bestimmen basierend auf Farbe/ Form
            self.carry_to_corner(corner)

            # 6. Возврат в центр
            self.return_to_start()

        print("Работа завершена.")


def main():
    robot = RobotController()
    robot.run()


if __name__ == "__main__":
    main()