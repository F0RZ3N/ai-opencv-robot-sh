"""Тесты RobotController: навигация по маркеру ID 1, углы по цвету, цикл.

Камера, Detector и EV3Client подменены фейками — без железа и сети.
"""

import json
import math

import numpy as np
import pytest


def frame():
    return np.zeros((480, 640, 3), dtype=np.uint8)


class FakeCap:
    def __init__(self, frames):
        self.frames = list(frames)

    def read(self):
        if self.frames:
            return True, self.frames.pop(0)
        return False, None


class FakeDetector:
    """process() отдаёт фигуры по сценарию, detectAruco() — маркеры."""

    def __init__(self, figs_script, markers):
        self.figs_script = list(figs_script)
        self.markers = markers
        self.img = None
        self.JSONout = "[]"

    def process(self):
        figs = self.figs_script.pop(0) if self.figs_script else []
        self.JSONout = json.dumps(figs)

    def detectAruco(self):
        return self.markers


class FakeClient:
    def __init__(self):
        self.calls = []

    def _rec(self, name, *args):
        self.calls.append((name,) + args)
        return {"status": "ok"}

    def move(self, distance, speed=None):
        return self._rec("move", distance, speed)

    def rotate(self, angle, speed=None):
        return self._rec("rotate", angle, speed)

    def grab(self):
        return self._rec("grab")

    def release(self):
        return self._rec("release")

    def stop(self):
        return self._rec("stop")


ROBOT_AT_CENTER = {"id": 1, "center": (320.0, 240.0), "angle": 0.0}


def make_robot(controller_cls, figs_script, markers, n_frames=15):
    robot = controller_cls()
    robot.cap = FakeCap([frame() for _ in range(n_frames)])
    robot.detector = FakeDetector(figs_script, markers)
    robot.ev3 = FakeClient()
    return robot


def fig(color, x, y, shape="square"):
    return {"color": color, "shape": shape, "x": x, "y": y, "area": 5000}


def test_normalize_angle(controller_cls):
    n = controller_cls._normalize_angle
    assert n(190) == pytest.approx(-170)
    assert n(-190) == pytest.approx(170)
    assert n(360) == pytest.approx(0)
    assert n(180) == pytest.approx(-180)
    assert n(0) == 0


def test_corner_xy(controller_cls):
    f = frame()
    assert controller_cls._corner_xy(f, "left_top") == (60, 60)
    assert controller_cls._corner_xy(f, "right_top") == (580, 60)
    assert controller_cls._corner_xy(f, "left_bottom") == (60, 420)
    assert controller_cls._corner_xy(f, "right_bottom") == (580, 420)


def test_full_cycle_red_to_left_top(controller_cls, controller_mod):
    robot = make_robot(controller_cls, [[fig("red", 500, 240)]], [ROBOT_AT_CENTER])
    robot.run()
    calls = robot.ev3.calls

    # подъезд: робот (320,240) курс 0, фигура (500,240) → прямо,
    # dist = 180px * 0.8 - 80 = 64 мм
    assert calls[0][0] == "move"
    assert calls[0][1] == pytest.approx(180 * controller_mod.MM_PER_PX
                                        - controller_mod.GRAB_OFFSET_MM)
    assert calls[1] == ("grab",)

    # угол left_top (60,60): dx=-260, dy=-180
    expected_turn = math.degrees(math.atan2(-180, -260))
    expected_dist = math.hypot(260, 180) * controller_mod.MM_PER_PX
    assert calls[2][0] == "rotate"
    assert calls[2][1] == pytest.approx(expected_turn, abs=0.1)
    assert calls[3][0] == "move"
    assert calls[3][1] == pytest.approx(expected_dist, abs=0.1)

    assert calls[4] == ("release",)
    assert calls[5][0] == "move" and calls[5][1] == -controller_mod.BACK_OFF_MM

    # пустые сканы: поворот SCAN_STEP_DEG, затем останов
    tail = calls[6:]
    assert tail[-1] == ("stop",)
    assert all(c == ("rotate", controller_mod.SCAN_STEP_DEG,
                     controller_mod.SCAN_SPEED) for c in tail[:-1])
    assert len(tail) - 1 == controller_mod.MAX_SCAN_STEPS


@pytest.mark.parametrize("color,corner,expected_turn", [
    ("red", "left_top", math.degrees(math.atan2(-180, -260))),
    ("green", "right_top", math.degrees(math.atan2(-180, 260))),
    ("blue", "left_bottom", math.degrees(math.atan2(180, -260))),
    ("yellow", "right_bottom", math.degrees(math.atan2(180, 260))),
])
def test_color_to_corner(controller_cls, controller_mod, color, corner, expected_turn):
    assert controller_mod.COLOR_TO_CORNER[color] == corner
    robot = make_robot(controller_cls, [[fig(color, 500, 240)]], [ROBOT_AT_CENTER])
    robot.run()
    rot = [c for c in robot.ev3.calls if c[0] == "rotate"
           and c[1] != controller_mod.SCAN_STEP_DEG]
    assert rot, "ожидался поворот к углу"
    assert rot[0][1] == pytest.approx(expected_turn, abs=0.1)


def test_robot_marker_lost(controller_cls, controller_mod):
    robot = make_robot(controller_cls, [[fig("red", 500, 240)]], markers=[])
    robot.run()
    calls = robot.ev3.calls
    assert ("grab",) not in calls
    # MAX_SCAN_STEPS+1 попыток, каждая с поворотом на шаг сканирования
    rots = [c for c in calls if c[0] == "rotate"]
    assert len(rots) == controller_mod.MAX_SCAN_STEPS + 1
    assert calls[-1] == ("stop",)


def test_camera_dies(controller_cls):
    robot = make_robot(controller_cls, [], [ROBOT_AT_CENTER], n_frames=1)
    robot.run()
    assert robot.ev3.calls[-1] == ("stop",)


def test_no_figures_finishes(controller_cls, controller_mod):
    robot = make_robot(controller_cls, [], [ROBOT_AT_CENTER])
    robot.run()
    calls = robot.ev3.calls
    assert ("grab",) not in calls
    assert calls[-1] == ("stop",)
    assert len(calls) == controller_mod.MAX_SCAN_STEPS + 1


def test_navigate_uses_marker_heading(controller_cls, controller_mod):
    # робот смотрит вниз (+90°), цель справа (0°) → доворот -90°
    marker = {"id": 1, "center": (320.0, 240.0), "angle": 90.0}
    robot = make_robot(controller_cls, [], [marker])
    ok = robot._navigate_to(frame(), (500, 240))
    assert ok
    assert robot.ev3.calls[0][0] == "rotate"
    assert robot.ev3.calls[0][1] == pytest.approx(-90)
    assert robot.ev3.calls[1][0] == "move"
    assert robot.ev3.calls[1][1] == pytest.approx(180 * controller_mod.MM_PER_PX)
