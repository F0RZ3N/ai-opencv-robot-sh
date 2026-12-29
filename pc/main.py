"""
main.py — просмотр камеры с детекцией ArUco и фигур (отладка зрения).

Маркер робота — ID 1: выделяется зелёной рамкой и подписью ROBOT.
Клавиша q — выход.

Использование (на PC):
    python3 main.py
"""

import cv2

import detector


def videoCapture(cameraInt):
    detect = detector.Detector(0)
    vcapt = cv2.VideoCapture(cameraInt)

    if not vcapt.isOpened():
        return "err: camera {} not opened".format(cameraInt)

    try:
        while True:
            got, img = vcapt.read()
            if not got:
                print("failed to get img from camera")
                continue

            detect.img = img
            detect.process()
            data = detect.detectAruco()

            cv2.imshow("ArUco", detect.img)
            cv2.imshow("Mask", detect.maskimg)

            for m in data:
                tag = "ROBOT" if m["id"] == detector.ROBOT_MARKER_ID else "marker"
                print("{} ID {}: center=({:.1f}, {:.1f}), angle={:.1f} deg".format(
                    tag, m["id"], m["center"][0], m["center"][1], m["angle"]))

            key = cv2.waitKey(1) & 0xFF  # graceful q
            if key == ord('q'):
                break
    finally:
        vcapt.release()
        cv2.destroyAllWindows()

    return "ok"


if __name__ == "__main__":
    print(videoCapture(0))
