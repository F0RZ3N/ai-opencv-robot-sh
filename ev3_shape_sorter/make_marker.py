"""
make_marker.py — генерация ArUco-маркера для печати.

По умолчанию — маркер робота ID 1 (DICT_4X4_50), 600×600 px
с белой рамкой (маркеру нужна светлая кайма для детекции).

Использование (на PC):
    python3 make_marker.py            # robot_marker_1.png
    python3 make_marker.py 2 800      # marker_2.png, 800 px
"""

import sys

import cv2
import numpy as np

from detector import ARUCO_DICT, ROBOT_MARKER_ID


def make_marker(marker_id, size=600, border=60):
    dictionary = cv2.aruco.getPredefinedDictionary(ARUCO_DICT)
    if hasattr(cv2.aruco, "generateImageMarker"):
        marker = cv2.aruco.generateImageMarker(dictionary, marker_id, size)
    else:
        marker = np.zeros((size, size), dtype=np.uint8)
        cv2.aruco.drawMarker(dictionary, marker_id, size, marker, 1)
    return cv2.copyMakeBorder(marker, border, border, border, border,
                              cv2.BORDER_CONSTANT, value=255)


def main():
    marker_id = int(sys.argv[1]) if len(sys.argv) > 1 else ROBOT_MARKER_ID
    size = int(sys.argv[2]) if len(sys.argv) > 2 else 600
    img = make_marker(marker_id, size)
    name = ("robot_marker_{}.png".format(marker_id)
            if marker_id == ROBOT_MARKER_ID else "marker_{}.png".format(marker_id))
    cv2.imwrite(name, img)
    print("Сохранён {}: ID {}, словарь DICT_4X4_50, {} px + рамка".format(
        name, marker_id, size))


if __name__ == "__main__":
    main()
