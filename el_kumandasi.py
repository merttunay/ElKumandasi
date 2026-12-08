import argparse
from pathlib import Path
from time import monotonic_ns

import cv2
import mediapipe as mp
import numpy as np

ROOT = Path(__file__).resolve().parent
WINDOW = "El Kumandasi"
SAMPLE_SLIDE = ROOT / "assets" / "ornek-slayt.png"
MODEL_PATH = ROOT / "models" / "hand_landmarker.task"
FONT = cv2.FONT_HERSHEY_SIMPLEX
BACKGROUND = (28, 23, 18)
WHITE = (250, 247, 240)
MUTED = (172, 163, 151)
MINT = (194, 249, 117)
INK = (62, 198, 255)
CONTROL_MARGIN = 0.12
PINCH_START = 0.30
PINCH_END = 0.44
CLEAR_HOLD_MS = 1000
EXTENDED_FINGERS = ((8, 6), (12, 10), (16, 14), (20, 18))
SLIDE_AREA = (24, 75, 928, 522)
CAMERA_AREA = (980, 120, 210, 158)


class Pointer:
    def __init__(self):
        self.position = None

    def update(self, fingertip):
        if fingertip is None or not (0 <= fingertip.x <= 1 and 0 <= fingertip.y <= 1):
            self.position = None
            return None

        measured = np.array([fingertip.x, fingertip.y])
        position = np.clip((measured - CONTROL_MARGIN) / (1 - 2 * CONTROL_MARGIN), 0, 1)
        if self.position is None:
            self.position = position
        else:
            self.position = self.position + 0.48 * (position - self.position)
        return self.position


class HandGestures:
    def __init__(self):
        self.drawing = False
        self.clear_progress = 0.0
        self.hold_origin = None
        self.hold_start = 0
        self.last_frame_ms = None

    def update(self, hand, frame_size, now_ms, has_ink):
        if self.last_frame_ms is not None and now_ms - self.last_frame_ms > 250:
            self.hold_origin = None
        self.last_frame_ms = now_ms

        if hand is None:
            self.drawing = False
            self.hold_origin = None
            self.clear_progress = 0.0
            return False

        points = np.array([(point.x, point.y) for point in hand]) * frame_size
        wrist = points[0]
        palm_size = np.linalg.norm(points[9] - wrist)
        if palm_size < 12:
            self.drawing = False
            self.hold_origin = None
            self.clear_progress = 0.0
            return False

        pinch = np.linalg.norm(points[4] - points[8]) / palm_size
        self.drawing = pinch <= (PINCH_END if self.drawing else PINCH_START)
        open_palm = has_ink and pinch >= 0.80 and all(
            np.linalg.norm(points[tip] - wrist) - np.linalg.norm(points[joint] - wrist) >= 0.27 * palm_size
            for tip, joint in EXTENDED_FINGERS
        )
        if not open_palm:
            self.hold_origin = None
            self.clear_progress = 0.0
            return False

        palm_center = points[[0, 5, 9, 13, 17]].mean(axis=0)
        if self.hold_origin is None or np.linalg.norm(palm_center - self.hold_origin) > 0.35 * palm_size:
            self.hold_origin = palm_center
            self.hold_start = now_ms

        self.clear_progress = min((now_ms - self.hold_start) / CLEAR_HOLD_MS, 1.0)
        return self.clear_progress >= 1.0


def create_tracker():
    options = mp.tasks.vision.HandLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL_PATH)),
        running_mode=mp.tasks.vision.RunningMode.VIDEO,
        num_hands=1,
        min_hand_detection_confidence=0.55,
        min_hand_presence_confidence=0.55,
        min_tracking_confidence=0.55,
    )
    return mp.tasks.vision.HandLandmarker.create_from_options(options)


def load_slide(path):
    image = cv2.imread(str(path), cv2.IMREAD_COLOR)
    if image is None:
        raise RuntimeError(f"Slayt açılamadı: {path}")
    return image


def fit_image(image, area):
    x, y, width, height = area
    source_height, source_width = image.shape[:2]
    scale = min(width / source_width, height / source_height)
    fitted_width = max(1, round(source_width * scale))
    fitted_height = max(1, round(source_height * scale))
    interpolation = cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR
    fitted = cv2.resize(image, (fitted_width, fitted_height), interpolation=interpolation)
    return fitted, (x + (width - fitted_width) // 2, y + (height - fitted_height) // 2)


def place_image(canvas, image, origin):
    x, y = origin
    height, width = image.shape[:2]
    canvas[y:y + height, x:x + width] = image


def slide_point(slide, position):
    height, width = slide.shape[:2]
    return round(position[0] * (width - 1)), round(position[1] * (height - 1))


def draw_laser(slide, position, color):
    x, y = slide_point(slide, position)
    cv2.circle(slide, (x, y), 17, (148, 200, 80), 1, cv2.LINE_AA)
    cv2.circle(slide, (x, y), 9, (31, 83, 46), -1, cv2.LINE_AA)
    cv2.circle(slide, (x, y), 7, color, -1, cv2.LINE_AA)
    cv2.circle(slide, (x, y), 3, WHITE, -1, cv2.LINE_AA)


def label(canvas, value, point, size=0.49, color=WHITE, weight=1):
    cv2.putText(canvas, value, point, FONT, size, color, weight, cv2.LINE_AA)


def render(slide, slide_origin, camera, fingertip, position, gestures):
    canvas = np.full((640, 1214, 3), BACKGROUND, dtype=np.uint8)
    label(canvas, "EL KUMANDASI", (24, 43), size=0.87, weight=2)
    cv2.line(canvas, (24, 58), (1190, 58), (70, 57, 46), 1, cv2.LINE_AA)
    cv2.line(canvas, (966, 75), (966, 597), (70, 57, 46), 1, cv2.LINE_AA)
    label(canvas, "KAMERA", (980, 101), color=MUTED)

    preview, origin = fit_image(camera, CAMERA_AREA)
    preview_height, preview_width = preview.shape[:2]
    guide_start = (round(preview_width * CONTROL_MARGIN), round(preview_height * CONTROL_MARGIN))
    guide_end = (preview_width - 1 - guide_start[0], preview_height - 1 - guide_start[1])
    cv2.rectangle(preview, guide_start, guide_end, MINT, 1, cv2.LINE_AA)
    if position is not None:
        point = (round(fingertip.x * (preview_width - 1)), round(fingertip.y * (preview_height - 1)))
        cv2.circle(preview, point, 4, WHITE, -1, cv2.LINE_AA)
    place_image(canvas, preview, origin)

    if gestures.clear_progress > 0:
        label(canvas, "SILMEK ICIN BEKLE", (980, 312), color=MINT, weight=2)
        cv2.rectangle(canvas, (980, 324), (1190, 328), MUTED, -1)
        cv2.rectangle(canvas, (980, 324), (980 + round(210 * gestures.clear_progress), 328), MINT, -1)
    elif gestures.drawing:
        label(canvas, "CIZILIYOR", (980, 312), color=INK, weight=2)
    elif position is not None:
        label(canvas, "ISARETCI HAZIR", (980, 312), color=MINT, weight=2)
    else:
        label(canvas, "EL BEKLENIYOR", (980, 312), color=MUTED, weight=2)

    label(canvas, "Cizmek icin basparmak ve", (980, 366))
    label(canvas, "isaret parmagini birlestir.", (980, 387))
    label(canvas, "Silmek icin acik avucunu", (980, 426))
    label(canvas, "1 saniye sabit tut.", (980, 447))
    label(canvas, "ESC  CIKIS", (980, 593), color=MUTED)

    visible_slide = slide.copy()
    if position is not None:
        draw_laser(visible_slide, position, INK if gestures.drawing else MINT)
    place_image(canvas, visible_slide, slide_origin)
    return canvas


def play(slide, camera_index):
    fitted_slide, slide_origin = fit_image(slide, SLIDE_AREA)
    annotated_slide = fitted_slide.copy()
    pointer = Pointer()
    gestures = HandGestures()
    previous_ink_point = None
    has_ink = False
    camera = cv2.VideoCapture(camera_index)
    try:
        if not camera.isOpened():
            raise RuntimeError("Kamera açılamadı. Sistem Ayarları'nda Terminal'in kamera iznini kontrol et.")

        camera.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)
        last_timestamp = -1
        with create_tracker() as tracker:
            cv2.namedWindow(WINDOW, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(WINDOW, 1214, 640)
            while True:
                ok, frame = camera.read()
                if not ok:
                    raise RuntimeError("Kamera görüntüsü okunamadı.")

                frame = cv2.flip(frame, 1)
                frame_height, frame_width = frame.shape[:2]
                reduced = cv2.resize(frame, (480, max(1, round(480 * frame_height / frame_width))))
                rgb = cv2.cvtColor(reduced, cv2.COLOR_BGR2RGB)
                image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
                last_timestamp = max(last_timestamp + 1, monotonic_ns() // 1_000_000)
                result = tracker.detect_for_video(image, last_timestamp)
                hand = result.hand_landmarks[0] if result.hand_landmarks else None
                fingertip = hand[8] if hand is not None else None
                position = pointer.update(fingertip)
                reduced_height, reduced_width = reduced.shape[:2]
                tracked_hand = hand if position is not None else None
                if gestures.update(tracked_hand, (reduced_width, reduced_height), last_timestamp, has_ink):
                    annotated_slide[:] = fitted_slide
                    has_ink = False
                    gestures.clear_progress = 0.0

                if gestures.drawing and position is not None:
                    point = slide_point(annotated_slide, position)
                    cv2.line(annotated_slide, previous_ink_point or point, point, INK, 4, cv2.LINE_AA)
                    previous_ink_point = point
                    has_ink = True
                else:
                    previous_ink_point = None

                cv2.imshow(WINDOW, render(annotated_slide, slide_origin, reduced, fingertip, position, gestures))
                if (cv2.waitKey(1) & 0xFF) == 27 or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    break
    finally:
        camera.release()
        cv2.destroyAllWindows()


def main():
    parser = argparse.ArgumentParser(description="Web kamerayla kontrol edilen sunum işaretçisi.")
    parser.add_argument("--slayt", type=Path, default=SAMPLE_SLIDE, help="PNG veya JPG slayt görseli.")
    parser.add_argument("--kamera", type=int, default=0, help="Kamera numarası. Varsayılan 0.")
    args = parser.parse_args()
    try:
        play(load_slide(args.slayt), args.kamera)
    except (RuntimeError, cv2.error) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
