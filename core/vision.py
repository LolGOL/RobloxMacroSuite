"""Lightweight NumPy + mss template matching and base64 image encoding utilities."""

from __future__ import annotations

import base64
import logging
import struct
from typing import Sequence

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QImage

from core import pixel_trigger, roblox_detector

logger = logging.getLogger(__name__)

MIN_TEMPLATE_SIZE = 8
MAX_TEMPLATE_SIZE = 300
MAX_DECODED_TEMPLATE_DIM = 1024
MAX_TEMPLATE_B64_CHARS = 1_500_000
DEFAULT_MATCH_THRESHOLD = 0.85
_CHUNK_ROWS = 48


def png_bytes_to_base64(png_bytes: bytes) -> str:
    """Encode raw PNG bytes into a plain ASCII base64 string."""
    if not png_bytes:
        raise ValueError("PNG bytes cannot be empty")
    return base64.b64encode(png_bytes).decode("ascii")


def base64_to_png_bytes(b64_str: str) -> bytes:
    """Decode a base64 string (with optional data-URI prefix) into PNG bytes."""
    if not isinstance(b64_str, str):
        raise ValueError("Base64 image string must be a string")
    raw = b64_str.strip()
    if not raw:
        raise ValueError("Base64 image string cannot be empty")
    if "," in raw and raw.lower().startswith("data:image/"):
        raw = raw.split(",", 1)[1].strip()
    if len(raw) > MAX_TEMPLATE_B64_CHARS:
        raise ValueError(f"Base64 image string exceeds limit ({len(raw)} > {MAX_TEMPLATE_B64_CHARS} chars)")
    try:
        data = base64.b64decode(raw, validate=True)
    except Exception as exc:
        raise ValueError(f"Invalid base64 image data: {exc}") from exc
    if not data:
        raise ValueError("Decoded PNG bytes are empty")
    return data


_PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def validate_template_b64(b64_str: str) -> tuple[int, int]:
    """Validate base64 PNG template string and return (width, height) without full decode."""
    png_bytes = base64_to_png_bytes(b64_str)
    if len(png_bytes) < 24 or not png_bytes.startswith(_PNG_SIGNATURE) or png_bytes[12:16] != b"IHDR":
        raise ValueError("Invalid PNG template header")
    width, height = struct.unpack(">II", png_bytes[16:24])
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid PNG template dimensions: {width}x{height}")
    if width > MAX_DECODED_TEMPLATE_DIM or height > MAX_DECODED_TEMPLATE_DIM:
        raise ValueError(
            f"Template dimensions ({width}x{height}) exceed safety limit {MAX_DECODED_TEMPLATE_DIM}"
        )
    return int(width), int(height)


def clamp_qimage_size(image: QImage, max_size: int = MAX_TEMPLATE_SIZE) -> tuple[QImage, bool]:
    """Scale QImage down keeping aspect ratio if either dimension exceeds max_size."""
    if image.isNull():
        raise ValueError("QImage is null")
    limit = max(MIN_TEMPLATE_SIZE, int(max_size))
    if image.width() <= limit and image.height() <= limit:
        return image, False
    scaled = image.scaled(
        limit,
        limit,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    return scaled, True


def qimage_to_png_bytes(image: QImage) -> bytes:
    """Serialize a QImage into PNG bytes."""
    if image.isNull():
        raise ValueError("Cannot encode a null QImage")
    byte_array = QByteArray()
    buffer = QBuffer(byte_array)
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
        raise RuntimeError("Failed to open QBuffer for PNG encoding")
    try:
        if not image.save(buffer, "PNG"):
            raise RuntimeError("Failed to serialize QImage as PNG")
    finally:
        buffer.close()
    return bytes(byte_array.data())


def png_bytes_to_qimage(png_bytes: bytes) -> QImage:
    """Deserialize PNG bytes into a QImage."""
    if not png_bytes:
        raise ValueError("PNG bytes cannot be empty")
    image = QImage.fromData(png_bytes, "PNG")
    if image.isNull():
        raise ValueError("Failed to decode PNG bytes into QImage")
    if image.width() > MAX_DECODED_TEMPLATE_DIM or image.height() > MAX_DECODED_TEMPLATE_DIM:
        raise ValueError(
            f"Decoded template dimensions ({image.width()}x{image.height()}) exceed safety limit {MAX_DECODED_TEMPLATE_DIM}"
        )
    return image


def qimage_to_base64(image: QImage, max_size: int | None = None) -> str:
    """Encode a QImage as a PNG base64 string (optionally capping max dimensions)."""
    target = image
    if max_size is not None:
        target, was_scaled = clamp_qimage_size(image, max_size=max_size)
        if was_scaled:
            logger.warning(
                "Template scaled from %dx%d to %dx%d to keep JSON profile lightweight",
                image.width(),
                image.height(),
                target.width(),
                target.height(),
            )
    return png_bytes_to_base64(qimage_to_png_bytes(target))


def base64_to_qimage(b64_str: str) -> QImage:
    """Decode a PNG base64 string into a QImage."""
    return png_bytes_to_qimage(base64_to_png_bytes(b64_str))


def qimage_to_rgb_array(image: QImage) -> np.ndarray:
    """Convert a QImage into a contiguous (H, W, 3) uint8 RGB NumPy array."""
    if image.isNull():
        raise ValueError("Cannot convert null QImage to RGB array")
    rgb_img = image.convertToFormat(QImage.Format.Format_RGB888)
    width = rgb_img.width()
    height = rgb_img.height()
    bpl = rgb_img.bytesPerLine()
    mv = rgb_img.constBits()
    raw = np.frombuffer(mv, dtype=np.uint8)
    expected = height * bpl
    if raw.size < expected:
        raise ValueError("QImage buffer is smaller than expected")
    rows = raw[:expected].reshape((height, bpl))
    out = np.array(rows[:, : width * 3].reshape((height, width, 3)), dtype=np.uint8, copy=True, order="C")
    del mv
    return out


def rgb_array_to_qimage(rgb: np.ndarray) -> QImage:
    """Convert a (H, W, 3) uint8 RGB NumPy array into a detached QImage."""
    arr = np.asarray(rgb, dtype=np.uint8)
    if arr.ndim != 3 or arr.shape[2] != 3 or arr.shape[0] <= 0 or arr.shape[1] <= 0:
        raise ValueError(f"Expected (H, W, 3) RGB array, got shape {arr.shape}")
    contig = np.ascontiguousarray(arr)
    height, width, _ = contig.shape
    return QImage(contig.data, width, height, width * 3, QImage.Format.Format_RGB888).copy()


def base64_to_rgb_array(b64_str: str) -> np.ndarray:
    """Decode a PNG base64 string into a (H, W, 3) uint8 RGB NumPy array."""
    return qimage_to_rgb_array(base64_to_qimage(b64_str))


def rgb_array_to_base64(rgb: np.ndarray, max_size: int | None = None) -> str:
    """Encode a (H, W, 3) uint8 RGB NumPy array as a PNG base64 string."""
    return qimage_to_base64(rgb_array_to_qimage(rgb), max_size=max_size)


def get_search_region(
    search_rect: Sequence[int] | None = None,
) -> tuple[int, int, int, int]:
    """Resolve active screen search bounds (left, top, right, bottom).

    Uses explicit `search_rect` if provided, else Roblox client rect if available,
    else primary monitor bounds via mss.
    """
    if search_rect is not None:
        if len(search_rect) != 4:
            raise ValueError(f"Invalid search_rect length: {len(search_rect)}")
        left, top, right, bottom = (int(v) for v in search_rect)
        if right <= left or bottom <= top:
            raise ValueError(f"Empty or inverted search_rect: {(left, top, right, bottom)}")
        return left, top, right, bottom

    client_rect = roblox_detector.get_roblox_client_rect()
    if client_rect is not None:
        left, top, right, bottom = client_rect
        if right > left and bottom > top:
            return int(left), int(top), int(right), int(bottom)

    sct = pixel_trigger._get_sct()
    monitors = sct.monitors
    mon = monitors[1] if len(monitors) > 1 else monitors[0]
    left = int(mon["left"])
    top = int(mon["top"])
    width = max(1, int(mon["width"]))
    height = max(1, int(mon["height"]))
    return left, top, left + width, top + height


def capture_region_rgb(
    search_rect: Sequence[int] | None = None,
) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    """Capture screen region via mss as ((H, W, 3) uint8 RGB array, (left, top, right, bottom))."""
    left, top, right, bottom = get_search_region(search_rect)
    width = right - left
    height = bottom - top
    sct = pixel_trigger._get_sct()
    shot = sct.grab({"left": left, "top": top, "width": width, "height": height})
    rgb = getattr(shot, "rgb", None)
    if rgb is not None:
        arr = np.frombuffer(rgb, dtype=np.uint8).reshape((height, width, 3))
    else:
        bgra = np.frombuffer(shot.bgra, dtype=np.uint8).reshape((height, width, 4))
        arr = np.ascontiguousarray(bgra[:, :, 2::-1])
    return arr, (left, top, right, bottom)


def _normalize_rgb_float(arr: np.ndarray) -> np.ndarray:
    data = np.asarray(arr, dtype=np.float32)
    if data.ndim == 2:
        data = np.repeat(data[:, :, np.newaxis], 3, axis=2)
    elif data.ndim == 3 and data.shape[2] == 1:
        data = np.repeat(data, 3, axis=2)
    elif data.ndim == 3 and data.shape[2] == 4:
        data = data[:, :, :3]
    elif data.ndim != 3 or data.shape[2] != 3:
        raise ValueError(f"Expected 2D or 3-channel image array, got shape {data.shape}")
    return data


def _integral_image_2d(plane: np.ndarray) -> np.ndarray:
    h, w = plane.shape
    out = np.zeros((h + 1, w + 1), dtype=np.float64)
    np.cumsum(plane.astype(np.float64), axis=0, out=out[1:, 1:])
    np.cumsum(out[1:, 1:], axis=1, out=out[1:, 1:])
    return out


def _box_sums_from_integral(sat: np.ndarray, bh: int, bw: int) -> np.ndarray:
    return sat[bh:, bw:] - sat[:-bh, bw:] - sat[bh:, :-bw] + sat[:-bh, :-bw]


def _ncc_map_rgb(frame_f: np.ndarray, tmpl_f: np.ndarray) -> np.ndarray:
    """Compute full-resolution 3-channel zero-mean NCC score map (out_h, out_w)."""
    fh, fw, _ = frame_f.shape
    th, tw, _ = tmpl_f.shape
    out_h = fh - th + 1
    out_w = fw - tw + 1
    if out_h <= 0 or out_w <= 0:
        return np.empty((0, 0), dtype=np.float32)

    n_elems = float(th * tw * 3)
    tmpl_mean = float(tmpl_f.mean())
    tmpl_zm = tmpl_f - tmpl_mean
    tmpl_energy = float(np.sum(tmpl_zm * tmpl_zm))

    # Flat / solid-color template fallback: normalized L1 similarity
    if tmpl_energy <= 1e-6:
        scores = np.empty((out_h, out_w), dtype=np.float32)
        tmpl_chw = np.transpose(tmpl_f, (2, 0, 1))
        for y0 in range(0, out_h, _CHUNK_ROWS):
            y1 = min(out_h, y0 + _CHUNK_ROWS)
            strip = frame_f[y0 : y1 + th - 1]
            win = sliding_window_view(strip, (th, tw), axis=(0, 1))  # (rows, out_w, 3, th, tw)
            mad = np.mean(np.abs(win - tmpl_chw), axis=(2, 3, 4))
            scores[y0:y1] = 1.0 - mad / 255.0
        return scores

    tmpl_norm = float(np.sqrt(tmpl_energy))

    plane_sum = np.sum(frame_f, axis=2)
    plane_sq = np.sum(frame_f * frame_f, axis=2)
    sat_sum = _integral_image_2d(plane_sum)
    sat_sq = _integral_image_2d(plane_sq)

    sum_p = _box_sums_from_integral(sat_sum, th, tw)
    sum_p2 = _box_sums_from_integral(sat_sq, th, tw)
    var_p = np.maximum(0.0, sum_p2 - (sum_p * sum_p) / n_elems)
    denom = np.sqrt(var_p) * tmpl_norm

    if out_h * out_w * th * tw > 200_000:
        f_fft = np.fft.rfft2(frame_f.astype(np.float64), s=(fh, fw), axes=(0, 1))
        t_fft = np.fft.rfft2(tmpl_zm[::-1, ::-1, :].astype(np.float64), s=(fh, fw), axes=(0, 1))
        dot_all = np.fft.irfft2((f_fft * t_fft).sum(axis=2), s=(fh, fw))[th - 1 : fh, tw - 1 : fw]
    else:
        tmpl_zm_chw = np.ascontiguousarray(np.transpose(tmpl_zm, (2, 0, 1)))
        dot_all = np.empty((out_h, out_w), dtype=np.float64)
        for y0 in range(0, out_h, _CHUNK_ROWS):
            y1 = min(out_h, y0 + _CHUNK_ROWS)
            strip = frame_f[y0 : y1 + th - 1]
            win = sliding_window_view(strip, (th, tw), axis=(0, 1))  # (rows, out_w, 3, th, tw)
            dot_all[y0:y1] = np.einsum("ijchw,chw->ij", win, tmpl_zm_chw)

    scores = np.zeros((out_h, out_w), dtype=np.float32)
    valid = denom > 1e-6
    scores[valid] = (dot_all[valid] / denom[valid]).astype(np.float32)
    return np.clip(scores, -1.0, 1.0)


def _box_downsample(arr_f: np.ndarray, stride: int) -> np.ndarray:
    h, w, c = arr_f.shape
    hc = h // stride
    wc = w // stride
    if hc <= 0 or wc <= 0:
        return arr_f
    cropped = arr_f[: hc * stride, : wc * stride, :]
    return cropped.reshape(hc, stride, wc, stride, c).mean(axis=(1, 3))


def _pick_coarse_candidates(
    coarse_scores: np.ndarray,
    min_score: float,
    nms_radius: int,
    max_candidates: int = 10,
) -> list[tuple[int, int]]:
    if coarse_scores.size == 0:
        return []
    ch, cw = coarse_scores.shape
    work = coarse_scores.copy()
    candidates: list[tuple[int, int]] = []

    # Always inspect the global coarse maximum first
    for idx in range(max_candidates):
        flat_idx = int(np.argmax(work))
        score = float(work.flat[flat_idx])
        if idx > 0 and score < min_score:
            break
        cy, cx = divmod(flat_idx, cw)
        candidates.append((int(cy), int(cx)))
        y0 = max(0, cy - nms_radius)
        y1 = min(ch, cy + nms_radius + 1)
        x0 = max(0, cx - nms_radius)
        x1 = min(cw, cx + nms_radius + 1)
        work[y0:y1, x0:x1] = -2.0

    return candidates


def find_template_in_frame(
    frame_rgb: np.ndarray,
    template_rgb: np.ndarray,
    *,
    offset_x: int = 0,
    offset_y: int = 0,
    threshold: float = DEFAULT_MATCH_THRESHOLD,
    coarse_stride: int | None = None,
) -> tuple[int, int, float] | None:
    """Find `template_rgb` inside `frame_rgb` via two-stage coarse-to-fine NCC.

    Returns `(center_x, center_y, confidence)` in screen coordinates (adjusted by
    `offset_x`, `offset_y`), or `None` if no match reaches `threshold`.
    """
    frame_f = _normalize_rgb_float(frame_rgb)
    tmpl_f = _normalize_rgb_float(template_rgb)

    fh, fw, _ = frame_f.shape
    th, tw, _ = tmpl_f.shape
    if th <= 0 or tw <= 0 or fh < th or fw < tw:
        return None

    thresh = max(0.0, min(1.0, float(threshold)))

    if coarse_stride is not None:
        stride = max(1, min(3, int(coarse_stride)))
    elif min(th, tw) >= 24 and min(fh, fw) >= 64:
        stride = 3
    elif min(th, tw) >= 12 and min(fh, fw) >= 36:
        stride = 2
    else:
        stride = 1

    # Guard against periodic textures whose variance collapses under box-downsampling
    if stride > 1:
        tmpl_std = float(np.std(tmpl_f))
        tmpl_c_probe = _box_downsample(tmpl_f, stride)
        if tmpl_std > 1.0 and float(np.std(tmpl_c_probe)) < tmpl_std * 0.25:
            stride = 2 if stride == 3 else 1
            if stride == 2 and float(np.std(_box_downsample(tmpl_f, 2))) < tmpl_std * 0.25:
                stride = 1

    best_score = -2.0
    best_x = 0
    best_y = 0

    if stride <= 1 or (fh // stride) <= (th // stride) or (fw // stride) <= (tw // stride):
        scores = _ncc_map_rgb(frame_f, tmpl_f)
        if scores.size == 0:
            return None
        flat_idx = int(np.argmax(scores))
        best_y, best_x = divmod(flat_idx, scores.shape[1])
        best_score = float(scores[best_y, best_x])
    else:
        frame_c = _box_downsample(frame_f, stride)
        tmpl_c = _box_downsample(tmpl_f, stride)
        coarse_scores = _ncc_map_rgb(frame_c, tmpl_c)
        if coarse_scores.size == 0:
            return None

        nms_r = max(2, min(tmpl_c.shape[0], tmpl_c.shape[1]) // 2)
        min_coarse = max(0.25, thresh - 0.35)
        candidates = _pick_coarse_candidates(coarse_scores, min_coarse, nms_radius=nms_r, max_candidates=10)

        pad = stride * 2
        for cy, cx in candidates:
            y0 = max(0, cy * stride - pad)
            x0 = max(0, cx * stride - pad)
            y1 = min(fh, cy * stride + th + pad)
            x1 = min(fw, cx * stride + tw + pad)
            roi = frame_f[y0:y1, x0:x1]
            fine_scores = _ncc_map_rgb(roi, tmpl_f)
            if fine_scores.size == 0:
                continue
            flat_idx = int(np.argmax(fine_scores))
            ly, lx = divmod(flat_idx, fine_scores.shape[1])
            score = float(fine_scores[ly, lx])
            if score > best_score:
                best_score = score
                best_x = x0 + lx
                best_y = y0 + ly

    if best_score < thresh:
        return None

    center_x = int(offset_x) + int(best_x) + tw // 2
    center_y = int(offset_y) + int(best_y) + th // 2
    confidence = float(max(0.0, min(1.0, best_score)))
    return center_x, center_y, confidence


def find_template_on_screen(
    template_rgb: np.ndarray,
    search_rect: Sequence[int] | None = None,
    threshold: float = DEFAULT_MATCH_THRESHOLD,
) -> tuple[int, int, float] | None:
    """Capture Roblox client area (or primary screen) and locate `template_rgb`.

    Returns `(center_x, center_y, confidence)` in physical screen pixels, or `None`.
    """
    tmpl_f = _normalize_rgb_float(template_rgb)
    th, tw, _ = tmpl_f.shape
    if th <= 0 or tw <= 0:
        return None

    if search_rect is not None:
        try:
            left, top, right, bottom = get_search_region(search_rect)
        except ValueError as exc:
            logger.debug("Invalid search region for template match: %s", exc)
            return None
        if (bottom - top) < th or (right - left) < tw:
            return None
        target_rect: Sequence[int] | None = (left, top, right, bottom)
    else:
        target_rect = None

    frame_rgb, (cap_left, cap_top, _right, _bottom) = capture_region_rgb(target_rect)
    return find_template_in_frame(
        frame_rgb,
        tmpl_f,
        offset_x=cap_left,
        offset_y=cap_top,
        threshold=threshold,
    )
