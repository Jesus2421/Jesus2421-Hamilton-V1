from __future__ import annotations

import ctypes
import struct
import sys
import zlib
from ctypes import wintypes


MAX_SCREEN_PIXELS = 20_000_000
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class VisionError(Exception):
    """Raised when a screen capture cannot be created."""


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    checksum = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", checksum)


def _encode_bgra_png(width: int, height: int, pixels: bytes) -> bytes:
    if width <= 0 or height <= 0 or len(pixels) != width * height * 4:
        raise VisionError("La captura de pantalla tiene dimensiones o datos no válidos.")

    scanlines = bytearray()
    for y in range(height):
        scanlines.append(0)
        row_offset = y * width * 4
        for x in range(width):
            pixel_offset = row_offset + x * 4
            blue, green, red = pixels[pixel_offset : pixel_offset + 3]
            scanlines.extend((red, green, blue))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        PNG_SIGNATURE
        + _png_chunk(b"IHDR", header)
        + _png_chunk(b"IDAT", zlib.compress(scanlines))
        + _png_chunk(b"IEND", b"")
    )


def _capture_windows_screen() -> bytes:
    try:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    except OSError as exc:
        raise VisionError(f"No se pudieron cargar las API de captura de Windows: {exc}") from exc

    handle = ctypes.c_void_p
    user32.GetSystemMetrics.argtypes = [wintypes.INT]
    user32.GetSystemMetrics.restype = wintypes.INT
    user32.GetDC.argtypes = [handle]
    user32.GetDC.restype = handle
    user32.ReleaseDC.argtypes = [handle, handle]
    user32.ReleaseDC.restype = wintypes.INT

    gdi32.CreateCompatibleDC.argtypes = [handle]
    gdi32.CreateCompatibleDC.restype = handle
    gdi32.CreateCompatibleBitmap.argtypes = [handle, wintypes.INT, wintypes.INT]
    gdi32.CreateCompatibleBitmap.restype = handle
    gdi32.SelectObject.argtypes = [handle, handle]
    gdi32.SelectObject.restype = handle
    gdi32.BitBlt.argtypes = [
        handle,
        wintypes.INT,
        wintypes.INT,
        wintypes.INT,
        wintypes.INT,
        handle,
        wintypes.INT,
        wintypes.INT,
        wintypes.DWORD,
    ]
    gdi32.BitBlt.restype = wintypes.BOOL
    gdi32.DeleteObject.argtypes = [handle]
    gdi32.DeleteObject.restype = wintypes.BOOL
    gdi32.DeleteDC.argtypes = [handle]
    gdi32.DeleteDC.restype = wintypes.BOOL

    class BitmapInfoHeader(ctypes.Structure):
        _fields_ = [
            ("biSize", wintypes.DWORD),
            ("biWidth", wintypes.LONG),
            ("biHeight", wintypes.LONG),
            ("biPlanes", wintypes.WORD),
            ("biBitCount", wintypes.WORD),
            ("biCompression", wintypes.DWORD),
            ("biSizeImage", wintypes.DWORD),
            ("biXPelsPerMeter", wintypes.LONG),
            ("biYPelsPerMeter", wintypes.LONG),
            ("biClrUsed", wintypes.DWORD),
            ("biClrImportant", wintypes.DWORD),
        ]

    class BitmapInfo(ctypes.Structure):
        _fields_ = [
            ("bmiHeader", BitmapInfoHeader),
            ("bmiColors", wintypes.DWORD * 3),
        ]

    gdi32.GetDIBits.argtypes = [
        handle,
        handle,
        wintypes.UINT,
        wintypes.UINT,
        handle,
        ctypes.POINTER(BitmapInfo),
        wintypes.UINT,
    ]
    gdi32.GetDIBits.restype = wintypes.INT

    left = user32.GetSystemMetrics(76)
    top = user32.GetSystemMetrics(77)
    width = user32.GetSystemMetrics(78)
    height = user32.GetSystemMetrics(79)
    if width <= 0 or height <= 0 or width * height > MAX_SCREEN_PIXELS:
        raise VisionError("La resolución de pantalla no es válida o supera el límite de captura.")

    screen_dc = user32.GetDC(None)
    if not screen_dc:
        raise VisionError(f"No se pudo acceder a la pantalla: {ctypes.WinError(ctypes.get_last_error())}")

    memory_dc = None
    bitmap = None
    previous_bitmap = None
    bitmap_selected = False
    try:
        memory_dc = gdi32.CreateCompatibleDC(screen_dc)
        bitmap = gdi32.CreateCompatibleBitmap(screen_dc, width, height)
        if not memory_dc or not bitmap:
            raise VisionError(f"No se pudo preparar la captura: {ctypes.WinError(ctypes.get_last_error())}")

        previous_bitmap = gdi32.SelectObject(memory_dc, bitmap)
        if not previous_bitmap or previous_bitmap == ctypes.c_void_p(-1).value:
            raise VisionError(f"No se pudo seleccionar la imagen: {ctypes.WinError(ctypes.get_last_error())}")
        bitmap_selected = True

        raster_operation = 0x00CC0020 | 0x40000000
        if not gdi32.BitBlt(memory_dc, 0, 0, width, height, screen_dc, left, top, raster_operation):
            raise VisionError(f"No se pudo copiar la pantalla: {ctypes.WinError(ctypes.get_last_error())}")

        gdi32.SelectObject(memory_dc, previous_bitmap)
        bitmap_selected = False

        info = BitmapInfo()
        info.bmiHeader.biSize = ctypes.sizeof(BitmapInfoHeader)
        info.bmiHeader.biWidth = width
        info.bmiHeader.biHeight = -height
        info.bmiHeader.biPlanes = 1
        info.bmiHeader.biBitCount = 32
        info.bmiHeader.biCompression = 0
        info.bmiHeader.biSizeImage = width * height * 4
        pixels = (ctypes.c_ubyte * info.bmiHeader.biSizeImage)()
        rows = gdi32.GetDIBits(
            screen_dc,
            bitmap,
            0,
            height,
            ctypes.cast(pixels, handle),
            ctypes.byref(info),
            0,
        )
        if rows != height:
            raise VisionError(f"No se pudieron leer los píxeles: {ctypes.WinError(ctypes.get_last_error())}")
        return _encode_bgra_png(width, height, bytes(pixels))
    finally:
        if bitmap_selected and memory_dc and previous_bitmap:
            gdi32.SelectObject(memory_dc, previous_bitmap)
        if bitmap:
            gdi32.DeleteObject(bitmap)
        if memory_dc:
            gdi32.DeleteDC(memory_dc)
        user32.ReleaseDC(None, screen_dc)


def capture_screen_png() -> bytes:
    if sys.platform != "win32":
        raise VisionError("La captura de pantalla solo está disponible en Windows.")
    return _capture_windows_screen()
