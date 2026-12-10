import argparse
import subprocess
from functools import lru_cache
from math import atan2, degrees
from pathlib import Path
from tempfile import TemporaryDirectory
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
NEUTRAL_ANGLE = 14
TURN_ANGLE = 28
GESTURE_HOLD_MS = 100
CLEAR_AFTER_TURN_MS = 850
EXTENDED_FINGERS = ((8, 6), (12, 10), (16, 14), (20, 18))
SLIDE_AREA = (24, 75, 928, 522)
CAMERA_AREA = (980, 120, 210, 158)
PREVIOUS_KEYS = (ord("a"), ord("A"), 0xF702, 0x250000, 0xFF51)
NEXT_KEYS = (ord("d"), ord("D"), 0xF703, 0x270000, 0xFF53)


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


class PageTilt:
    def __init__(self):
        self.reset()

    def reset(self):
        self.armed = False
        self.pose = None
        self.pose_since = 0

    def update(self, angles, now_ms):
        if angles is None:
            self.reset()
            return 0

        if all(abs(angle) <= NEUTRAL_ANGLE for angle in angles):
            pose = 0
        elif all(TURN_ANGLE <= angle <= 105 for angle in angles):
            pose = 1
        elif all(-105 <= angle <= -TURN_ANGLE for angle in angles):
            pose = -1
        else:
            pose = None

        if pose != self.pose:
            self.pose = pose
            self.pose_since = now_ms
            return 0
        if pose is None or now_ms - self.pose_since < GESTURE_HOLD_MS:
            return 0
        if pose == 0:
            self.armed = True
            return 0
        if not self.armed:
            return 0

        self.armed = False
        return pose


def finger_angle(points, base, tip):
    dx, dy = points[tip] - points[base]
    return degrees(atan2(dx, -dy))


class HandGestures:
    def __init__(self):
        self.drawing = False
        self.clear_progress = 0.0
        self.hold_origin = None
        self.hold_start = 0
        self.last_frame_ms = None
        self.page_tilt = PageTilt()
        self.clear_ready_at = 0

    def update(self, hand, frame_size, now_ms, has_ink, multiple_pages):
        if self.last_frame_ms is not None and now_ms - self.last_frame_ms > 250:
            self.hold_origin = None
            self.page_tilt.reset()
        self.last_frame_ms = now_ms

        if hand is None:
            self.drawing = False
            self.hold_origin = None
            self.clear_progress = 0.0
            self.page_tilt.reset()
            return False, 0

        points = np.array([(point.x, point.y) for point in hand]) * frame_size
        wrist = points[0]
        palm_size = np.linalg.norm(points[9] - wrist)
        if palm_size < 12:
            self.drawing = False
            self.hold_origin = None
            self.clear_progress = 0.0
            self.page_tilt.reset()
            return False, 0

        pinch = np.linalg.norm(points[4] - points[8]) / palm_size
        self.drawing = pinch <= (PINCH_END if self.drawing else PINCH_START)
        extended = tuple(
            np.linalg.norm(points[tip] - wrist) - np.linalg.norm(points[joint] - wrist) >= 0.27 * palm_size
            for tip, joint in EXTENDED_FINGERS
        )
        open_palm = pinch >= 0.80 and all(extended)
        two_fingers = multiple_pages and pinch > PINCH_END and extended == (True, True, False, False)
        angles = (finger_angle(points, 5, 8), finger_angle(points, 9, 12)) if two_fingers else None
        turn = self.page_tilt.update(angles, now_ms)
        palm_center = points[[0, 5, 9, 13, 17]].mean(axis=0)
        if not open_palm or not has_ink or now_ms < self.clear_ready_at:
            self.hold_origin = None
            self.clear_progress = 0.0
            return False, turn

        if self.hold_origin is None or np.linalg.norm(palm_center - self.hold_origin) > 0.35 * palm_size:
            self.hold_origin = palm_center
            self.hold_start = now_ms

        self.clear_progress = min((now_ms - self.hold_start) / CLEAR_HOLD_MS, 1.0)
        return self.clear_progress >= 1.0, 0

    def page_changed(self, now_ms):
        self.hold_origin = None
        self.clear_progress = 0.0
        self.page_tilt.reset()
        self.clear_ready_at = now_ms + CLEAR_AFTER_TURN_MS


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


def run_pdf_command(command):
    try:
        return subprocess.run(command, capture_output=True, check=True, timeout=60).stdout
    except subprocess.TimeoutExpired as error:
        raise RuntimeError("PDF işlemi zaman aşımına uğradı.") from error
    except subprocess.CalledProcessError as error:
        detail = error.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(detail or "PDF işlemi tamamlanamadı.") from error
    except OSError as error:
        raise RuntimeError("PDF için macOS komut satırı araçları gerekli. xcode-select --install komutunu kullan.") from error


class PdfPages:
    def __init__(self, path, directory):
        self.path = path
        self.renderer = Path(directory) / "pdf_sayfa"
        run_pdf_command([
            "/usr/bin/swiftc", "-module-cache-path", str(Path(directory) / "modules"),
            str(ROOT / "pdf_sayfa.swift"), "-o", str(self.renderer),
        ])
        self.count = int(run_pdf_command([self.renderer, "count", self.path]))

    def load(self, index):
        png = run_pdf_command([self.renderer, "render", self.path, str(index)])
        page = cv2.imdecode(np.frombuffer(png, dtype=np.uint8), cv2.IMREAD_COLOR)
        if page is None:
            raise RuntimeError(f"{index + 1}. PDF sayfası açılamadı.")
        return page


class SlideDeck:
    def __init__(self, count, read_page):
        self.count = count
        self.index = 0
        self.annotations = {}
        self.load = lru_cache(maxsize=4)(lambda index: fit_image(read_page(index), SLIDE_AREA))
        self.slide, self.origin = self.load(0)

    @property
    def has_ink(self):
        return self.index in self.annotations

    @property
    def visible(self):
        return self.annotations.get(self.index, self.slide)

    def draw(self, start, end):
        if not self.has_ink:
            self.annotations[self.index] = self.slide.copy()
        cv2.line(self.annotations[self.index], start, end, INK, 4, cv2.LINE_AA)

    def clear(self):
        self.annotations.pop(self.index, None)

    def move(self, direction):
        target = self.index + direction
        if direction == 0 or not 0 <= target < self.count:
            return False
        self.slide, self.origin = self.load(target)
        self.index = target
        return True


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


def render(deck, camera, fingertip, position, gestures):
    canvas = np.full((640, 1214, 3), BACKGROUND, dtype=np.uint8)
    label(canvas, "EL KUMANDASI", (24, 43), size=0.87, weight=2)
    page_label = f"{deck.index + 1} / {deck.count}"
    label_width = cv2.getTextSize(page_label, FONT, 0.63, 2)[0][0]
    label(canvas, page_label, (952 - label_width, 42), size=0.63, color=MINT, weight=2)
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
    elif gestures.drawing and position is not None:
        label(canvas, "CIZILIYOR", (980, 312), color=INK, weight=2)
    elif gestures.page_tilt.armed:
        label(canvas, "IKI PARMAK HAZIR", (980, 312), color=MINT, weight=2)
    elif position is not None:
        label(canvas, "ISARETCI HAZIR", (980, 312), color=MINT, weight=2)
    else:
        label(canvas, "EL BEKLENIYOR", (980, 312), color=MUTED, weight=2)

    label(canvas, "Cizmek icin basparmak ve", (980, 366))
    label(canvas, "isaret parmagini birlestir.", (980, 387))
    label(canvas, "Silmek icin acik avucunu", (980, 426))
    label(canvas, "1 saniye sabit tut.", (980, 447))
    if deck.count > 1:
        label(canvas, "Isaret ve orta parmagi", (980, 486))
        label(canvas, "dik tut, saga/sola yatir.", (980, 507))
        label(canvas, "OK TUSLARI / A - D", (980, 554), color=MUTED)
    label(canvas, "ESC  CIKIS", (980, 593), color=MUTED)

    visible_slide = deck.visible.copy()
    if position is not None:
        draw_laser(visible_slide, position, INK if gestures.drawing else MINT)
    place_image(canvas, visible_slide, deck.origin)
    return canvas


def play(deck, camera_index):
    pointer = Pointer()
    gestures = HandGestures()
    previous_ink_point = None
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
                clear, turn = gestures.update(
                    hand, (reduced_width, reduced_height), last_timestamp,
                    deck.has_ink and position is not None, deck.count > 1,
                )
                if deck.move(turn):
                    gestures.page_changed(last_timestamp)
                    previous_ink_point = None
                if clear:
                    deck.clear()
                    gestures.clear_progress = 0.0

                if gestures.drawing and position is not None:
                    point = slide_point(deck.slide, position)
                    deck.draw(previous_ink_point or point, point)
                    previous_ink_point = point
                else:
                    previous_ink_point = None

                cv2.imshow(WINDOW, render(deck, reduced, fingertip, position, gestures))
                key = cv2.waitKeyEx(1)
                if key == 27 or cv2.getWindowProperty(WINDOW, cv2.WND_PROP_VISIBLE) < 1:
                    break
                direction = -1 if key in PREVIOUS_KEYS else 1 if key in NEXT_KEYS else 0
                if deck.move(direction):
                    gestures.page_changed(last_timestamp)
                    previous_ink_point = None
    finally:
        camera.release()
        cv2.destroyAllWindows()


def main():
    parser = argparse.ArgumentParser(description="Web kamerayla kontrol edilen sunum işaretçisi.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--slayt", type=Path, default=SAMPLE_SLIDE, help="PNG, JPG veya PDF slayt dosyası.")
    source.add_argument("--pdf", type=Path, help="Çok sayfalı PDF sunumu.")
    parser.add_argument("--kamera", type=int, default=0, help="Kamera numarası. Varsayılan 0.")
    args = parser.parse_args()
    try:
        pdf_path = args.pdf or (args.slayt if args.slayt.suffix.lower() == ".pdf" else None)
        if pdf_path is None:
            play(SlideDeck(1, lambda _: load_slide(args.slayt)), args.kamera)
        else:
            pdf_path = pdf_path.expanduser().resolve()
            if not pdf_path.is_file():
                raise RuntimeError(f"PDF bulunamadı: {pdf_path}")
            print("PDF açılıyor...", flush=True)
            with TemporaryDirectory(prefix="el-kumandasi-pdf-") as directory:
                pages = PdfPages(pdf_path, directory)
                play(SlideDeck(pages.count, pages.load), args.kamera)
    except (RuntimeError, cv2.error) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
