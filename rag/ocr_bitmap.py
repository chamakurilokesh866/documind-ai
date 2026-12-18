"""Tiny offline reader for clean black-on-white pictures.

Remote OCR (a vision model or OCR.space) is used when those keys are
set. This module is the fallback that needs no binary and no network:
it paints and reads a built-in 5×7 font. Photos and fancy fonts still
need the remote engines; a blank result is a miss, never a guess.
"""

from __future__ import annotations

import struct
import zlib

# 5 columns × 7 rows, '1' = ink. Shared by the painter and the reader
# so a picture we create is read back as the same letters.
_FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01111", "10000", "10000", "10000", "10000", "10000", "01111"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01111", "10000", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
    "J": ("00111", "00010", "00010", "00010", "10010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00010", "00100", "01000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "10000", "11110", "00001", "00001", "11110"),
    "6": ("01110", "10000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00001", "01110"),
}


def render_text_png(text: str, *, scale: int = 4) -> bytes:
    """Black capitals on white, the picture ``read_image_text`` can read."""
    text = "".join(ch if ch in _FONT or ch == " " else " " for ch in text.upper())
    gap = scale
    glyph_w, glyph_h = 5 * scale, 7 * scale
    margin = 3 * scale
    width = margin * 2 + max(1, len(text)) * (glyph_w + gap)
    height = margin * 2 + glyph_h
    pixels = [[255] * width for _ in range(height)]
    x = margin
    for ch in text:
        if ch == " ":
            x += glyph_w + gap
            continue
        rows = _FONT[ch]
        for ry, row in enumerate(rows):
            for rx, bit in enumerate(row):
                if bit != "1":
                    continue
                for dy in range(scale):
                    for dx in range(scale):
                        pixels[margin + ry * scale + dy][x + rx * scale + dx] = 0
        x += glyph_w + gap
    return _png_gray(pixels)


def read_image_text(data: bytes) -> str:
    """Read built-in-font text from a PNG. Empty string if it isn't one."""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ""
    try:
        pixels = _png_gray_decode(data)
    except ValueError:
        return ""
    if not pixels or not pixels[0]:
        return ""
    ink = [[1 if px < 160 else 0 for px in row] for row in pixels]
    height, width = len(ink), len(ink[0])
    lines: list[str] = []
    y = 0
    while y < height:
        if not any(ink[y]):
            y += 1
            continue
        y1 = y
        while y < height and any(ink[y]):
            y += 1
        lines.append(_read_line(ink, y1, y, width))
    return " ".join(part for part in lines if part).strip()


def text_from_visual(data: bytes) -> str:
    """Read a PNG, or every PNG embedded in a PDF/container."""
    if data.startswith(b"\x89PNG"):
        return read_image_text(data)
    found: list[str] = []
    start = 0
    while True:
        index = data.find(b"\x89PNG\r\n\x1a\n", start)
        if index < 0:
            break
        end = data.find(b"IEND", index)
        if end < 0:
            break
        blob = data[index:end + 8]
        text = read_image_text(blob)
        if text:
            found.append(text)
        start = end + 8
    return "\n".join(found).strip()


def _read_line(ink: list[list[int]], y0: int, y1: int, width: int) -> str:
    glyphs: list[tuple[int, int]] = []
    x = 0
    while x < width:
        if not any(ink[y][x] for y in range(y0, y1)):
            x += 1
            continue
        x0 = x
        while x < width and any(ink[y][x] for y in range(y0, y1)):
            x += 1
        glyphs.append((x0, x))
    if not glyphs:
        return ""
    chars: list[str] = []
    previous = None
    for x0, x1 in glyphs:
        if previous is not None and x0 - previous > (y1 - y0) * 0.55:
            chars.append(" ")
        chars.append(_match(ink, x0, x1, y0, y1))
        previous = x1
    return "".join(chars).strip()


def _match(ink, x0, x1, y0, y1) -> str:
    w, h = max(1, x1 - x0), max(1, y1 - y0)
    rows = []
    for ry in range(7):
        bits = []
        sy = y0 + min(h - 1, int((ry + 0.5) * h / 7))
        for rx in range(5):
            sx = x0 + min(w - 1, int((rx + 0.5) * w / 5))
            bits.append("1" if ink[sy][sx] else "0")
        rows.append("".join(bits))
    best, score = "", -1
    for ch, pattern in _FONT.items():
        same = sum(a == b for pat, got in zip(pattern, rows) for a, b in zip(pat, got))
        if same > score:
            best, score = ch, same
    return best if score >= 28 else ""


def _png_gray(pixels: list[list[int]]) -> bytes:
    height, width = len(pixels), len(pixels[0])
    raw = b"".join(b"\x00" + bytes(row) for row in pixels)
    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def _png_gray_decode(data: bytes) -> list[list[int]]:
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("not a png")
    pos, width, height, idat = 8, 0, 0, b""
    color = depth = interlace = 0
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        tag = data[pos + 4:pos + 8]
        payload = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if tag == b"IHDR":
            width, height, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", payload)
        elif tag == b"IDAT":
            idat += payload
        elif tag == b"IEND":
            break
    if interlace or depth != 8 or color not in (0, 2) or width < 1 or height < 1:
        raise ValueError("unsupported png")
    channels = 1 if color == 0 else 3
    raw = zlib.decompress(idat)
    stride = width * channels
    rows: list[list[int]] = []
    i, prev = 0, [0] * stride
    for _ in range(height):
        filt = raw[i]
        i += 1
        scan = bytearray(raw[i:i + stride])
        i += stride
        recon = bytearray(stride)
        for n, value in enumerate(scan):
            left = recon[n - channels] if n >= channels else 0
            up = prev[n]
            ul = prev[n - channels] if n >= channels else 0
            if filt == 1:
                value = (value + left) & 255
            elif filt == 2:
                value = (value + up) & 255
            elif filt == 3:
                value = (value + ((left + up) // 2)) & 255
            elif filt == 4:
                value = (value + _paeth(left, up, ul)) & 255
            recon[n] = value
        prev = list(recon)
        if channels == 1:
            rows.append(list(recon))
        else:
            rows.append([recon[n] for n in range(0, stride, 3)])
    return rows


def _paeth(left: int, up: int, ul: int) -> int:
    estimate = left + up - ul
    pa, pb, pc = abs(estimate - left), abs(estimate - up), abs(estimate - ul)
    if pa <= pb and pa <= pc:
        return left
    return up if pb <= pc else ul
