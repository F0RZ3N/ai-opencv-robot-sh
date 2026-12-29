"""Тесты Detector: фигуры (цвет/форма) и ArUco, маркер робота ID 1."""

import json
import math

import cv2
import numpy as np
import pytest


WHITE = (255, 255, 255)


def blank(w=640, h=480):
    return np.full((h, w, 3), 255, dtype=np.uint8)


def make_marker_img(marker_id, size=200, offset=(220, 140), canvas=(640, 480)):
    """Белый кадр с маркером DICT_4X4_50 в позиции offset."""
    dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
    if hasattr(cv2.aruco, "generateImageMarker"):
        marker = cv2.aruco.generateImageMarker(dictionary, marker_id, size)
    else:
        marker = np.zeros((size, size), dtype=np.uint8)
        cv2.aruco.drawMarker(dictionary, marker_id, size, marker, 1)
    img = blank(*canvas)
    x, y = offset
    marker_bgr = cv2.cvtColor(marker, cv2.COLOR_GRAY2BGR)
    img[y:y + size, x:x + size] = marker_bgr
    return img


# ----------------------------------------------------------------------
# фигуры
# ----------------------------------------------------------------------
def test_no_image(detector_cls):
    det = detector_cls(0)  # старый API: индекс камеры
    assert det.img is None
    assert det.process() == []
    assert det.JSONout == "[]"


def test_detect_shapes_and_colors(detector_cls):
    img = blank()
    cv2.rectangle(img, (100, 100), (180, 180), (0, 0, 255), -1)      # красный квадрат
    cv2.circle(img, (400, 300), 50, (255, 0, 0), -1)                 # синий круг
    pts = np.array([[500, 100], [560, 200], [440, 200]])
    cv2.fillPoly(img, [pts], (0, 200, 0))                            # зелёный треугольник
    cv2.rectangle(img, (100, 300), (180, 380), (0, 255, 255), -1)    # жёлтый квадрат

    det = detector_cls(img)
    figs = det.process()
    found = {(f["color"], f["shape"]) for f in figs}
    assert ("red", "square") in found
    assert ("blue", "circle") in found
    assert ("green", "triangle") in found
    assert ("yellow", "square") in found
    assert json.loads(det.JSONout) == figs
    assert det.maskimg is not None


def test_shape_centers(detector_cls):
    img = blank()
    cv2.rectangle(img, (100, 100), (180, 180), (0, 0, 255), -1)
    det = detector_cls(img)
    fig = det.process()[0]
    assert abs(fig["x"] - 140) < 5
    assert abs(fig["y"] - 140) < 5


def test_small_noise_ignored(detector_cls):
    img = blank()
    cv2.rectangle(img, (10, 10), (15, 15), (0, 0, 255), -1)  # 25 px² < MIN_AREA
    assert detector_cls(img).process() == []


def test_crop_rect(detector_cls):
    img = blank()
    cv2.rectangle(img, (100, 100), (180, 180), (0, 0, 255), -1)
    det = detector_cls(img)
    det.cropRect = (300, 300, 200, 150)  # квадрат вне области
    assert det.process() == []
    det.cropRect = (50, 50, 200, 200)    # квадрат внутри, центр со смещением
    fig = det.process()[0]
    assert abs(fig["x"] - 140) < 5 and abs(fig["y"] - 140) < 5


# ----------------------------------------------------------------------
# ArUco: маркер робота ID 1
# ----------------------------------------------------------------------
def test_robot_marker_id_1(detector_cls, detector_mod):
    assert detector_mod.ROBOT_MARKER_ID == 1
    img = make_marker_img(1)
    det = detector_cls(img)
    markers = det.detectAruco()
    assert len(markers) == 1
    m = markers[0]
    assert m["id"] == 1
    assert abs(m["center"][0] - 320) < 5
    assert abs(m["center"][1] - 240) < 5
    assert abs(m["angle"]) < 5  # невыровненный маркер смотрит «вправо» (0°)


def test_find_robot(detector_cls):
    det = detector_cls(make_marker_img(1))
    robot = det.detect_robot()
    assert robot is not None and robot["id"] == 1


def test_other_marker_is_not_robot(detector_cls):
    det = detector_cls(make_marker_img(2))
    markers = det.detectAruco()
    assert len(markers) == 1 and markers[0]["id"] == 2
    assert det.find_robot(markers) is None


def test_no_markers(detector_cls):
    det = detector_cls(blank())
    assert det.detectAruco() == []
    assert det.detect_robot() is None


def test_marker_angle_rotation(detector_cls):
    img = make_marker_img(1)
    rotated = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
    det = detector_cls(rotated)
    m = det.detect_robot()
    assert m is not None
    # по часовой на 90°: курс ~ +90° (Y кадра вниз)
    assert abs(m["angle"] - 90) < 5


def test_robot_and_shapes_together(detector_cls):
    img = make_marker_img(1)
    cv2.circle(img, (100, 400), 40, (255, 0, 0), -1)
    det = detector_cls(img)
    figs = det.process()
    assert any(f["color"] == "blue" for f in figs)
    assert det.detect_robot()["id"] == 1
