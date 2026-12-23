"""Synthetic authorised test footage generator.

All frames are computer-generated. No real vehicle, plate, or camera is used.
This keeps the demo free of personal data while still exercising the full CV
pipeline (plate localisation -> OCR -> matching -> alerting).
"""
from __future__ import annotations

import io
import random

import cv2
import numpy as np
from PIL import Image, ImageDraw

from .font import load_font

_REGION_PREFIXES = ["L", "W", "S", "AG", "AB", "B", "D", "F", "N", "P", "K", "M"]
_VEHICLE_TYPES = ("car", "motorcycle")


def random_plate(rng: random.Random | None = None) -> str:
    rng = rng or random.Random()
    prefix = rng.choice(_REGION_PREFIXES)
    digits = "".join(str(rng.randint(0, 9)) for _ in range(rng.randint(2, 4)))
    suffix = "".join(rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(rng.randint(2, 3)))
    return f"{prefix} {digits} {suffix}"


def _draw_vehicle(canvas: np.ndarray, vehicle_type: str, rng: random.Random) -> tuple[int, int, int, int]:
    """Draw a stylised vehicle and return the plate rectangle (x, y, w, h)."""
    height, width = canvas.shape[:2]
    image = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(image)

    body_color = rng.choice([(46, 54, 66), (120, 32, 38), (30, 70, 120), (200, 200, 205), (34, 34, 34)])
    if vehicle_type == "motorcycle":
        body_w, body_h = 360, 320
        left = width // 2 - body_w // 2 + rng.randint(-140, 140)
        top = height // 2 - 40 + rng.randint(-30, 30)
        draw.rounded_rectangle([left + 70, top + 150, left + 290, top + 260], radius=20, fill=body_color)
        draw.ellipse([left + 20, top + 220, left + 120, top + 320], fill=(18, 18, 20), outline=(80, 80, 85), width=6)
        draw.ellipse([left + 240, top + 220, left + 340, top + 320], fill=(18, 18, 20), outline=(80, 80, 85), width=6)
        draw.rounded_rectangle([left + 120, top + 60, left + 250, top + 160], radius=16, fill=(28, 32, 40))
        plate_w, plate_h = 250, 78
        plate_x = left + 80
        plate_y = top + 180
    else:
        body_w, body_h = 760, 330
        left = width // 2 - body_w // 2 + rng.randint(-90, 90)
        top = height // 2 - 20 + rng.randint(-24, 24)
        draw.rounded_rectangle(
            [left, top + 80, left + body_w, top + 300], radius=42, fill=body_color
        )
        draw.rounded_rectangle(
            [left + 130, top, left + body_w - 130, top + 140], radius=38, fill=(62, 74, 90)
        )
        draw.rounded_rectangle(
            [left + 160, top + 18, left + body_w - 160, top + 112], radius=26, fill=(120, 160, 190)
        )
        draw.ellipse([left + 55, top + 235, left + 175, top + 335], fill=(16, 16, 18), outline=(70, 70, 75), width=7)
        draw.ellipse(
            [left + body_w - 175, top + 235, left + body_w - 55, top + 335],
            fill=(16, 16, 18),
            outline=(70, 70, 75),
            width=7,
        )
        plate_w, plate_h = 380, 104
        plate_x = left + body_w // 2 - plate_w // 2
        plate_y = top + 205

    draw.rounded_rectangle(
        [plate_x, plate_y, plate_x + plate_w, plate_y + plate_h],
        radius=8,
        fill=(245, 245, 238),
        outline=(20, 20, 20),
        width=4,
    )
    canvas[:] = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
    return plate_x, plate_y, plate_w, plate_h


def _draw_plate_text(canvas: np.ndarray, plate: str, rect: tuple[int, int, int, int]) -> None:
    x, y, w, h = rect
    image = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(image)
    font_size = int(h * 0.66)
    font = load_font(font_size)
    text = plate
    bbox = draw.textbbox((0, 0), text, font=font)
    while bbox[2] - bbox[0] > w - 26 and font_size > 18:
        font_size -= 2
        font = load_font(font_size)
        bbox = draw.textbbox((0, 0), text, font=font)
    text_w, text_h = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(
        (x + (w - text_w) / 2 - bbox[0], y + (h - text_h) / 2 - bbox[1]),
        text,
        fill=(12, 12, 12),
        font=font,
    )
    canvas[:] = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)


def render_synthetic_frame(
    plate: str | None = None,
    vehicle_type: str = "car",
    width: int = 1280,
    height: int = 720,
    seed: int | None = None,
) -> tuple[bytes, dict]:
    rng = random.Random(seed)
    vehicle_type = vehicle_type if vehicle_type in _VEHICLE_TYPES else "car"
    plate = plate or random_plate(rng)

    # Asphalt background with perspective-ish gradient.
    base = np.zeros((height, width, 3), dtype=np.uint8)
    base[:, :] = (38, 40, 44)
    gradient = np.linspace(24, 62, height, dtype=np.uint8).reshape(height, 1, 1)
    base = np.clip(base.astype(np.int16) + gradient.astype(np.int16), 0, 255).astype(np.uint8)

    for lane_x in (width // 3, 2 * width // 3):
        for y in range(0, height, 120):
            cv2.rectangle(base, (lane_x - 6, y + 20), (lane_x + 6, y + 90), (210, 210, 210), -1)
    cv2.line(base, (0, height - 120), (width, height - 120), (190, 190, 190), 4)

    plate_rect = _draw_vehicle(base, vehicle_type, rng)
    _draw_plate_text(base, plate, plate_rect)

    # Sensor realism: sensor noise, motion blur, exposure variation.
    noise = rng.randint(2, 12)
    noise_layer = np.random.default_rng(rng.randint(0, 2**31 - 1)).normal(0, noise, base.shape)
    frame = np.clip(base.astype(np.float32) + noise_layer, 0, 255).astype(np.uint8)
    if rng.random() < 0.75:
        frame = cv2.GaussianBlur(frame, (3, 3), 0)
    if rng.random() < 0.5:
        factor = rng.uniform(0.82, 1.14)
        frame = np.clip(frame.astype(np.float32) * factor, 0, 255).astype(np.uint8)

    ok, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 92])
    if not ok:  # pragma: no cover
        raise RuntimeError("Gagal meng-encode frame sintetis")

    truth = {
        "plate_number": plate,
        "vehicle_type": vehicle_type,
        "plate_bbox": {
            "x": plate_rect[0],
            "y": plate_rect[1],
            "w": plate_rect[2],
            "h": plate_rect[3],
        },
        "is_synthetic": True,
    }
    return encoded.tobytes(), truth


def render_plate_crop(plate: str, width: int = 420, height: int = 110) -> bytes:
    canvas = np.full((height, width, 3), 245, dtype=np.uint8)
    cv2.rectangle(canvas, (2, 2), (width - 3, height - 3), (18, 18, 18), 3)
    _draw_plate_text(canvas, plate, (2, 2, width - 4, height - 4))
    ok, encoded = cv2.imencode(".png", canvas)
    if not ok:  # pragma: no cover
        raise RuntimeError("Gagal membuat crop plat")
    return encoded.tobytes()


__all__ = ["render_synthetic_frame", "render_plate_crop", "random_plate"]
