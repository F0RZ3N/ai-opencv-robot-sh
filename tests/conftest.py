"""Общая настройка тестов.

- Подменяет pybricks фейковыми модулями (на PC его нет).
- Загружает pc/ и ev3/ модули по очереди: у обеих сторон пакет `comm`,
  поэтому между загрузками sys.modules очищается от comm.*.
  Ссылки на классы сохраняются — объекты модулей живут по ссылкам.
"""

import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PC = ROOT / "pc"
EV3 = ROOT / "ev3"


# ----------------------------------------------------------------------
# фейковый pybricks
# ----------------------------------------------------------------------
class FakeMotor:
    """Записывает все вызовы мотора в self.calls."""

    instances = {}

    def __init__(self, port, direction=None):
        self.port = port
        self.direction = direction
        self.calls = []
        FakeMotor.instances[port] = self

    def run(self, speed):
        self.calls.append(("run", speed))

    def run_angle(self, speed, angle, then=None, wait=True):
        self.calls.append(("run_angle", speed, angle, then, wait))

    def run_until_stalled(self, speed, then=None, duty_limit=None):
        self.calls.append(("run_until_stalled", speed, then, duty_limit))

    def stop(self):
        self.calls.append(("stop",))

    def hold(self):
        self.calls.append(("hold",))


def _install_fake_pybricks():
    pybricks = types.ModuleType("pybricks")
    ev3devices = types.ModuleType("pybricks.ev3devices")
    parameters = types.ModuleType("pybricks.parameters")
    tools = types.ModuleType("pybricks.tools")

    class Port:
        A, B, C, D = "A", "B", "C", "D"

    class Stop:
        COAST, BRAKE, HOLD = "coast", "brake", "hold"

    class Direction:
        CLOCKWISE, COUNTERCLOCKWISE = 1, -1

    ev3devices.Motor = FakeMotor
    parameters.Port = Port
    parameters.Stop = Stop
    parameters.Direction = Direction
    tools.wait = lambda ms: None

    pybricks.ev3devices = ev3devices
    pybricks.parameters = parameters
    pybricks.tools = tools
    sys.modules["pybricks"] = pybricks
    sys.modules["pybricks.ev3devices"] = ev3devices
    sys.modules["pybricks.parameters"] = parameters
    sys.modules["pybricks.tools"] = tools


def _purge_comm():
    for name in list(sys.modules):
        if name == "comm" or name.startswith("comm."):
            del sys.modules[name]


_install_fake_pybricks()

# --- PC-сторона ---
sys.path.insert(0, str(PC))
import detector as pc_detector          # noqa: E402
import controller as pc_controller      # noqa: E402
from comm import client as pc_client    # noqa: E402
from comm import protocol as pc_protocol  # noqa: E402

# --- EV3-сторона ---
_purge_comm()
sys.path.remove(str(PC))
sys.path.insert(0, str(EV3))
import movement as ev3_movement         # noqa: E402
import ev3_main                         # noqa: E402,F401
from comm import server as ev3_server   # noqa: E402
from comm import protocol as ev3_protocol  # noqa: E402


@pytest.fixture
def protocol():
    return pc_protocol


@pytest.fixture
def detector_cls():
    return pc_detector.Detector


@pytest.fixture
def detector_mod():
    return pc_detector


@pytest.fixture
def controller_cls():
    return pc_controller.RobotController


@pytest.fixture
def controller_mod():
    return pc_controller


@pytest.fixture
def client_cls():
    return pc_client.EV3Client


@pytest.fixture
def server_cls():
    return ev3_server.CommandServer


@pytest.fixture
def movement_cls():
    FakeMotor.instances.clear()
    return ev3_movement.Movement


@pytest.fixture
def fake_motor_cls():
    return FakeMotor
