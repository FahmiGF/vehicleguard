"""OCR adapters.

Priority:
1. PaddleOCR (production-grade, optional install).
2. Tesseract via pytesseract (optional install + binary).
3. Built-in template OCR for clean, generated plate crops (demo fallback).

The fallback is intentionally narrow: it is evaluated on synthetic plates. Real
deployments should install PaddleOCR and use authorised camera footage.
"""
from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass
from functools import lru_cache

import cv2
import numpy as np
from PIL import Image, ImageDraw

from .font import load_font

_ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
_TEMPLATE_SIZE = (64, 96)


@dataclass
class OCRResult:
    text: str
    confidence: float
    engine: str
    raw_text: str = ""


@lru_cache(maxsize=1)
def _paddle_engine():
    try:
        from paddleocr import PaddleOCR  # type: ignore

        return PaddleOCR(use_angle_cls=False, lang="en", show_log=False)
    except Exception:  # pragma: no cover - depends on optional install
        return None


def _tesseract_available() -> bool:
    if shutil.which("tesseract") is None:
        return False
    try:
        import pytesseract  # type: ignore  # noqa: F401

        return True
    except Exception:
        return False


def _format_indonesian(raw: str) -> str:
    cleaned = re.sub(r"[^A-Z0-9]", "", (raw or "").upper())
    match = re.fullmatch(r"([A-Z]{1,2})([0-9]{1,4})([A-Z]{0,3})", cleaned)
    if match:
        return " ".join(part for part in match.groups() if part)
    return cleaned


def _paddle_ocr(crop: np.ndarray) -> OCRResult | None:
    engine = _paddle_engine()
    if engine is None:
        return None
    try:
        results = engine.ocr(crop, cls=False)
        best_text, best_score = "", 0.0
        for block in results or []:
            for line in block or []:
                text, score = line[1][0], float(line[1][1])
                if score > best_score:
                    best_text, best_score = text, score
        if best_text:
            return OCRResult(_format_indonesian(best_text), best_score, "paddleocr", best_text)
    except Exception:  # pragma: no cover
        return None
    return None


def _tesseract_ocr(crop: np.ndarray) -> OCRResult | None:
    if not _tesseract_available():
        return None
    try:
        import pytesseract  # type: ignore

        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        data = pytesseract.image_to_data(
            binary,
            config="--psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789",
            output_type=pytesseract.Output.DICT,
        )
        words, scores = [], []
        for text, conf in zip(data.get("text", []), data.get("conf", [])):
            if text and text.strip():
                words.append(text.strip())
                try:
                    scores.append(max(0.0, float(conf) / 100.0))
                except ValueError:
                    pass
        raw = "".join(words)
        if raw:
            score = sum(scores) / len(scores) if scores else 0.0
            return OCRResult(_format_indonesian(raw), score, "tesseract", raw)
    except Exception:  # pragma: no cover
        return None
    return None


# ------------------------------------------------------------------ template OCR
def _normalize_glyph(glyph: np.ndarray) -> np.ndarray:
    """Scale a glyph to a fixed canvas while preserving its aspect ratio."""
    target_w, target_h = _TEMPLATE_SIZE
    if glyph is None or glyph.size == 0:
        return np.zeros((target_h, target_w), dtype=np.uint8)

    glyph = np.asarray(glyph, dtype=np.uint8)
    rows, cols = np.where(glyph > 18)
    if rows.size:
        glyph = glyph[rows.min() : rows.max() + 1, cols.min() : cols.max() + 1]

    height, width = glyph.shape
    if height == 0 or width == 0:
        return np.zeros((target_h, target_w), dtype=np.uint8)

    scale = min((target_h - 6) / height, (target_w - 6) / width)
    new_w = max(1, int(round(width * scale)))
    new_h = max(1, int(round(height * scale)))
    resized = cv2.resize(glyph, (new_w, new_h), interpolation=cv2.INTER_AREA)
    resized = cv2.normalize(resized, None, 0, 255, cv2.NORM_MINMAX)

    canvas = np.zeros((target_h, target_w), dtype=np.uint8)
    offset_x = (target_w - new_w) // 2
    offset_y = (target_h - new_h) // 2
    canvas[offset_y : offset_y + new_h, offset_x : offset_x + new_w] = resized
    return canvas


def _render_char(char: str) -> np.ndarray:
    canvas = Image.new("L", (180, 180), 0)
    draw = ImageDraw.Draw(canvas)
    font = load_font(132)
    draw.text((90, 90), char, fill=255, font=font, anchor="mm")
    return _normalize_glyph(np.array(canvas, dtype=np.uint8))


@lru_cache(maxsize=1)
def _templates() -> dict[str, np.ndarray]:
    return {char: _render_char(char) for char in _ALPHABET}


def _hole_count(glyph: np.ndarray) -> int:
    binary = (glyph > 80).astype(np.uint8) * 255
    contours, hierarchy = cv2.findContours(binary, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:
        return 0
    # Inner contours (holes) have a parent.
    return int(sum(1 for h in hierarchy[0] if h[3] != -1))


@lru_cache(maxsize=1)
def _template_holes() -> dict[str, int]:
    return {char: _hole_count(template) for char, template in _templates().items()}


def _score_glyph(candidate: np.ndarray, top_k: int = 4) -> list[tuple[str, float]]:
    candidate_holes = _hole_count(candidate)
    scores: list[tuple[str, float]] = []
    for char, template in _templates().items():
        if template.std() == 0:
            continue
        result = cv2.matchTemplate(candidate, template, cv2.TM_CCOEFF_NORMED)
        correlation = float(result[0][0])
        # Topology matters: C has no hole while O/0 has one. Penalising a hole
        # mismatch stops the classic C -> O OCR error.
        difference = abs(candidate_holes - _template_holes()[char])
        penalty = 1.0 if difference == 0 else max(0.30, 1.0 - 0.35 * difference)
        scores.append((char, correlation * penalty))
    scores.sort(key=lambda item: item[1], reverse=True)
    return scores[:top_k]


def _segment_characters(plate: np.ndarray) -> list[np.ndarray]:
    gray = cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY) if plate.ndim == 3 else plate
    # Preserve the plate's aspect ratio; stretching a 3.2:1 motorcycle plate
    # into 420x110 damages glyph shapes and causes S->G / D->O errors.
    source_h, source_w = gray.shape[:2]
    scale = 110.0 / max(1, source_h)
    resized_w = max(60, int(round(source_w * scale)))
    gray = cv2.resize(gray, (resized_w, 110), interpolation=cv2.INTER_CUBIC)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)

    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    height, width = binary.shape

    # Decide polarity from the plate interior, not the frame: plates usually
    # have a dark border that would otherwise flip the decision.
    inner = binary[int(height * 0.2) : int(height * 0.8), int(width * 0.1) : int(width * 0.9)]
    if inner.size and inner.mean() > 127:
        binary = cv2.bitwise_not(binary)  # characters become white

    count, _labels, stats, _centroids = cv2.connectedComponentsWithStats(binary, connectivity=8)
    components: list[tuple[int, int, int, int]] = []
    for index in range(1, count):
        x, y, comp_w, comp_h, area = stats[index]
        # Drop the plate frame and anything touching the crop edge.
        if x <= 3 or y <= 3 or x + comp_w >= width - 3 or y + comp_h >= height - 3:
            continue
        if comp_h < height * 0.32 or comp_h > height * 0.94:
            continue
        if comp_w < 3 or comp_w > width * 0.22:
            continue
        if area < max(12, int(comp_w * comp_h * 0.10)):
            continue
        components.append((x, y, comp_w, comp_h))

    components.sort(key=lambda item: item[0])
    glyphs = [
        _normalize_glyph(binary[y : y + comp_h, x : x + comp_w])
        for x, y, comp_w, comp_h in components[:12]
    ]
    return glyphs


def _decode_glyphs(glyphs: list[np.ndarray]) -> tuple[str, float]:
    """Constrained decoding for Indonesian plate layout.

    Real plates are ``[A-Z]{1,2} [0-9]{1,4} [A-Z]{0,3}``. Choosing the best
    split that satisfies this layout fixes most letter/digit lookalikes
    (``O`` vs ``0``, ``I`` vs ``1``) without inventing characters.
    """
    candidate_scores = [_score_glyph(glyph, top_k=6) for glyph in glyphs]
    total_glyphs = len(glyphs)
    best: tuple[float, str] | None = None

    for letter_prefix in (1, 2):
        for letter_suffix in (3, 2, 1, 0):
            digit_count = total_glyphs - letter_prefix - letter_suffix
            if not 1 <= digit_count <= 4:
                continue
            chosen: list[str] = []
            score_sum = 0.0
            valid = True
            for position, candidates in enumerate(candidate_scores):
                wants_digit = letter_prefix <= position < letter_prefix + digit_count
                pick = next(
                    (
                        (char, score)
                        for char, score in candidates
                        if (char.isdigit() if wants_digit else char.isalpha())
                    ),
                    None,
                )
                if pick is None:
                    valid = False
                    break
                chosen.append(pick[0])
                score_sum += pick[1]
            if valid and (best is None or score_sum > best[0]):
                best = (score_sum, "".join(chosen))

    if best is None:
        # Fallback: unconstrained best guess.
        chosen = []
        score_sum = 0.0
        for candidates in candidate_scores:
            if not candidates:
                continue
            chosen.append(candidates[0][0])
            score_sum += candidates[0][1]
        return "".join(chosen), score_sum / max(1, len(chosen))

    confidence = best[0] / max(1, total_glyphs)
    return best[1], confidence


def _template_ocr(crop: np.ndarray) -> OCRResult:
    glyphs = _segment_characters(crop)
    if not glyphs:
        return OCRResult("", 0.0, "template", "")

    raw, confidence = _decode_glyphs(glyphs)
    text = _format_indonesian(raw)
    return OCRResult(text, max(0.0, min(1.0, confidence)), "template", raw)


def read_plate(crop: np.ndarray) -> OCRResult:
    """Run the best available OCR engine on a plate crop."""
    if crop is None or crop.size == 0:
        return OCRResult("", 0.0, "none", "")
    for adapter in (_paddle_ocr, _tesseract_ocr):
        result = adapter(crop)
        if result and result.text:
            return result
    return _template_ocr(crop)


def available_engine() -> str:
    if _paddle_engine() is not None:
        return "paddleocr"
    if _tesseract_available():
        return "tesseract"
    return "template"


def configured_real_ocr() -> bool:
    return bool(os.environ.get("VG_OCR_ENGINE", "")) or available_engine() != "template"
