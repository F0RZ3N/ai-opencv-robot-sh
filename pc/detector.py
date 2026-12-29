"""
detector.py — зрение проекта (PC-сторона, OpenCV).

Две задачи:
1. ArUco-маркеры: позиция и курс робота. Маркер робота — ID 1
   (ROBOT_MARKER_ID), словарь DICT_4X4_50. Остальные маркеры
   возвращаются как есть (можно разметить ими поле).
2. Фигуры на поле: сегментация по цвету (HSV) + классификация формы
   по контуру (triangle / square / rectangle / pentagon / circle).

Использование:
    from detector import Detector, ROBOT_MARKER_ID

    det = Detector(frame)          # или Detector(0) — кадр задаётся позже
    det.img = frame
    det.process()                  # маски + фигуры -> det.JSONout
    markers = det.detectAruco()    # [{"id", "center", "angle"}, ...]
    robot = Detector.find_robot(markers)   # маркер ID 1 или None

Соглашение об угле (и для маркера, и для Movement.rotate):
    угол в градусах, 0 — вправо (+X кадра), растёт по часовой стрелке
    (кадр сверху, ось Y вниз). Поворот вправо у робота — положительный.
"""

import json
import math

import cv2
import numpy as np

# Маркер робота на поле
ROBOT_MARKER_ID = 1
ARUCO_DICT = cv2.aruco.DICT_4X4_50

# HSV-диапазоны цветов фигур (H: 0..179 в OpenCV)
COLOR_RANGES = {
    "red": [((0, 120, 70), (10, 255, 255)), ((170, 120, 70), (179, 255, 255))],
    "green": [((40, 70, 70), (80, 255, 255))],
    "blue": [((100, 120, 70), (130, 255, 255))],
    "yellow": [((20, 120, 70), (35, 255, 255))],
}

MIN_AREA = 400          # px², контуры меньше — шум
CIRCLE_CIRCULARITY = 0.75  # 4*pi*A / P² для круга ~ 1


def _make_aruco_detector():
    """Совместимость с OpenCV < 4.7 (detectMarkers) и >= 4.7 (ArucoDetector)."""
    dictionary = cv2.aruco.getPredefinedDictionary(ARUCO_DICT)
    if hasattr(cv2.aruco, "ArucoDetector"):
        params = cv2.aruco.DetectorParameters()
        return cv2.aruco.ArucoDetector(dictionary, params)
    params = cv2.aruco.DetectorParameters_create()
    return (dictionary, params)


def _aruco_detect(detector, gray):
    if hasattr(cv2.aruco, "ArucoDetector") and isinstance(detector, cv2.aruco.ArucoDetector):
        corners, ids, rejected = detector.detectMarkers(gray)
    else:
        dictionary, params = detector
        corners, ids, rejected = cv2.aruco.detectMarkers(gray, dictionary, parameters=params)
    return corners, ids


class Detector:
    """Детекция фигур (цвет/форма) и ArUco-маркеров на кадре сверху."""

    def __init__(self, img=None):
        # Detector(0) в старом main.py передавал индекс камеры — кадр
        # всё равно задаётся через .img перед обработкой.
        self.img = None if isinstance(img, int) else img
        self.maskimg = None
        self.JSONout = "[]"
        self.cropRect = None  # (x, y, w, h) — область детекции, None = весь кадр
        self._aruco = _make_aruco_detector()

    # ------------------------------------------------------------------
    # фигуры: цвет + форма
    # ------------------------------------------------------------------
    def _color_mask(self, hsv, color):
        mask = None
        for lo, hi in COLOR_RANGES[color]:
            m = cv2.inRange(hsv, np.array(lo), np.array(hi))
            mask = m if mask is None else cv2.bitwise_or(mask, m)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        return mask

    @staticmethod
    def _classify_shape(contour):
        """Форма по аппроксимации контура и компактности."""
        peri = cv2.arcLength(contour, True)
        if peri <= 0:
            return None
        approx = cv2.approxPolyDP(contour, 0.03 * peri, True)
        n = len(approx)
        if n == 3:
            return "triangle"
        if n == 4:
            x, y, w, h = cv2.boundingRect(approx)
            ratio = w / float(h)
            return "square" if 0.85 <= ratio <= 1.15 else "rectangle"
        if n == 5:
            return "pentagon"
        area = cv2.contourArea(contour)
        circularity = 4 * math.pi * area / (peri * peri)
        if circularity >= CIRCLE_CIRCULARITY:
            return "circle"
        return None

    def process(self):
        """Обработать self.img: маски цветов + список фигур в JSONout."""
        self.JSONout = "[]"
        if self.img is None:
            return []

        img = self.img
        ox, oy = 0, 0
        if self.cropRect is not None:
            x, y, w, h = self.cropRect
            self.img = img[y:y + h, x:x + w]
            img = img[y:y + h, x:x + w]
            ox, oy = x, y
        else:
            self.cropRect = cv2.selectROI("Select Area", img, fromCenter=False, showCrosshair=True)
            cv2.destroyWindow("Select Area")

        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        combined = np.zeros(hsv.shape[:2], dtype=np.uint8)
        figs = []

        for color in COLOR_RANGES:
            mask = self._color_mask(hsv, color)
            combined = cv2.bitwise_or(combined, mask)
            contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for c in contours:
                area = cv2.contourArea(c)
                if area < MIN_AREA:
                    continue
                shape = self._classify_shape(c)
                if shape is None:
                    continue
                m = cv2.moments(c)
                if m["m00"] == 0:
                    continue
                cx = m["m10"] / m["m00"] + ox
                cy = m["m01"] / m["m00"] + oy
                figs.append({
                    "shape": shape,
                    "color": color,
                    "x": round(cx, 1),
                    "y": round(cy, 1),
                    "area": round(area, 1),
                })

        self.maskimg = combined
        self.JSONout = json.dumps(figs, ensure_ascii=False)
        return figs

    # ------------------------------------------------------------------
    # ArUco: позиция и курс робота (маркер ID 1)
    # ------------------------------------------------------------------
    def detectAruco(self):
        """Найти маркеры: [{"id": int, "center": (x, y), "angle": deg}, ...].

        angle — курс маркера: направление его «верхней» стороны
        (угол 0 — вправо, по часовой стрелке, ось Y кадра вниз).
        Маркеры рисуются на self.img; маркер робота выделяется зелёным.
        """
        if self.img is None:
            return []
        gray = cv2.cvtColor(self.img, cv2.COLOR_BGR2GRAY)
        corners, ids = _aruco_detect(self._aruco, gray)
        markers = []
        if ids is None:
            return markers

        cv2.aruco.drawDetectedMarkers(self.img, corners, ids)
        for corner, mid in zip(corners, ids.flatten()):
            pts = corner[0]
            cx = float(pts[:, 0].mean())
            cy = float(pts[:, 1].mean())
            dx = pts[1][0] - pts[0][0]
            dy = pts[1][1] - pts[0][1]
            angle = math.degrees(math.atan2(dy, dx))
            marker = {"id": int(mid), "center": (cx, cy), "angle": angle}
            markers.append(marker)
            if int(mid) == ROBOT_MARKER_ID:
                p0 = tuple(int(v) for v in pts[0])
                p2 = tuple(int(v) for v in pts[2])
                cv2.rectangle(self.img, p0, p2, (0, 255, 0), 3)
                cv2.putText(self.img, "ROBOT (ID {})".format(ROBOT_MARKER_ID),
                            (p0[0], p0[1] - 10), cv2.FONT_HERSHEY_SIMPLEX,
                            0.6, (0, 255, 0), 2)
        return markers

    @staticmethod
    def find_robot(markers):
        """Вернуть маркер робота (ID 1) из списка маркеров или None."""
        for m in markers:
            if m["id"] == ROBOT_MARKER_ID:
                return m
        return None

    def detect_robot(self):
        """Найти маркер робота на текущем кадре (или None)."""
        return self.find_robot(self.detectAruco())
