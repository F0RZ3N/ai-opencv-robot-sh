"""Тесты Movement на фейковом pybricks: математика, знаки, параллельность."""

import math

import pytest


@pytest.fixture
def mv(movement_cls, fake_motor_cls):
    m = movement_cls()
    return m


def left(mv):
    return mv.left


def right(mv):
    return mv.right


def test_move_forward_parallel(mv):
    mv.move(100)
    angle = 100 / (math.pi * mv.WHEEL_DIAMETER) * 360
    la, ra = left(mv).calls, right(mv).calls
    assert len(la) == len(ra) == 1
    assert la[0][0] == ra[0][0] == "run_angle"
    assert la[0][1] == ra[0][1] == mv.DEFAULT_SPEED
    assert la[0][2] == pytest.approx(angle)
    assert ra[0][2] == pytest.approx(angle)
    # первый мотор не ждёт — оба стартуют одновременно
    assert la[0][4] is False
    assert ra[0][4] is True


def test_move_backward_signs(mv):
    mv.move(-100, speed=400)
    for motor in (left(mv), right(mv)):
        cmd, speed, angle, then, wait = motor.calls[0]
        assert speed == -400
        assert angle > 0


def test_move_zero_noop(mv):
    mv.move(0)
    assert left(mv).calls == [] and right(mv).calls == []


def test_rotate_right_signs(mv):
    mv.rotate(90)
    motor_angle = 90 * mv.TRACK_WIDTH / mv.WHEEL_DIAMETER
    lc, rc = left(mv).calls[0], right(mv).calls[0]
    # вправо: левое вперёд (+), правое назад (-)
    assert lc[1] == mv.TURN_SPEED
    assert rc[1] == -mv.TURN_SPEED
    assert lc[2] == pytest.approx(motor_angle)
    assert rc[2] == pytest.approx(motor_angle)
    assert lc[4] is False and rc[4] is True


def test_rotate_left_signs(mv):
    mv.rotate(-90, speed=200)
    assert left(mv).calls[0][1] == -200
    assert right(mv).calls[0][1] == 200
    assert left(mv).calls[0][2] > 0


def test_rotate_zero_noop(mv):
    mv.rotate(0)
    assert left(mv).calls == [] and right(mv).calls == []


def test_tank_primitives(mv):
    mv.forward()
    assert left(mv).calls[-1] == ("run", mv.DEFAULT_SPEED)
    assert right(mv).calls[-1] == ("run", mv.DEFAULT_SPEED)
    mv.backward(250)
    assert left(mv).calls[-1] == ("run", -250)
    assert right(mv).calls[-1] == ("run", -250)
    mv.turn_left()
    assert left(mv).calls[-1] == ("run", -mv.TURN_SPEED)
    assert right(mv).calls[-1] == ("run", mv.TURN_SPEED)
    mv.turn_right()
    assert left(mv).calls[-1] == ("run", mv.TURN_SPEED)
    assert right(mv).calls[-1] == ("run", -mv.TURN_SPEED)
    mv.stop()
    assert left(mv).calls[-1] == ("stop",) and right(mv).calls[-1] == ("stop",)
    mv.halt()
    assert left(mv).calls[-1] == ("hold",) and right(mv).calls[-1] == ("hold",)


def test_grab_release(mv):
    mv.grab()
    cmd, speed, then, duty = mv.grabber.calls[-1]
    assert cmd == "run_until_stalled"
    assert speed == -mv.GRABBER_SPEED and duty == 50
    mv.release()
    assert mv.grabber.calls[-1][1] == mv.GRABBER_SPEED


@pytest.mark.parametrize("corner,expected_heading", [
    ("right_top", 45.0),
    ("left_top", -45.0),
    ("right_bottom", 135.0),
    ("left_bottom", -135.0),
])
def test_move_to_corner(mv, corner, expected_heading):
    mv.move_to_corner(corner)
    lc, rc = left(mv).calls, right(mv).calls
    # 2 вызова на поворот + 2 на проезд
    assert len(lc) == len(rc) == 2
    rot_motor_angle = abs(expected_heading) * mv.TRACK_WIDTH / mv.WHEEL_DIAMETER
    assert lc[0][2] == pytest.approx(rot_motor_angle)
    sign = 1 if expected_heading > 0 else -1
    assert lc[0][1] == sign * mv.TURN_SPEED
    assert rc[0][1] == -sign * mv.TURN_SPEED
    x, y = mv.FIELD_CORNERS[corner]
    dist_angle = math.hypot(x, y) / (math.pi * mv.WHEEL_DIAMETER) * 360
    assert lc[1][2] == pytest.approx(dist_angle)
    assert lc[1][1] > 0 and rc[1][1] > 0  # едем вперёд


def test_move_to_corner_unknown(mv):
    with pytest.raises(ValueError):
        mv.move_to_corner("middle")
