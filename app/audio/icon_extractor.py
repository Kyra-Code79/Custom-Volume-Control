"""
icon_extractor.py — Extract application icons from .exe files using pywin32.
Falls back to a built-in speaker icon if extraction fails.
"""
from __future__ import annotations

import os
from functools import lru_cache
from typing import Optional

from PyQt6.QtGui import QIcon, QPixmap, QImage
from PyQt6.QtCore import Qt


@lru_cache(maxsize=256)
def get_app_icon(exe_path: str, size: int = 32) -> QPixmap:
    """
    Extract the icon from a Windows .exe file and return it as a QPixmap.
    Results are cached by exe_path so we only extract once per process.
    """
    if exe_path and os.path.isfile(exe_path):
        pixmap = _extract_win32_icon(exe_path, size)
        if pixmap is not None:
            return pixmap
    return _default_icon(size)


def _extract_win32_icon(exe_path: str, size: int) -> Optional[QPixmap]:
    """Use win32ui / win32gui to rip the first icon from the executable."""
    try:
        import win32ui
        import win32gui
        import win32con
        from PIL import Image
        import io

        large, small = win32gui.ExtractIconEx(exe_path, 0)
        if not large and not small:
            return None

        icons = large if large else small
        hicon = icons[0]

        # Destroy extras
        for extra in (large[1:] if large else []) + (small if large else small[1:]):
            win32gui.DestroyIcon(extra)

        # Create a device context and bitmap to render the icon
        hdc = win32ui.CreateDCFromHandle(win32gui.GetDC(0))
        mem_dc = hdc.CreateCompatibleDC()
        bmp = win32ui.CreateBitmap()
        bmp.CreateCompatibleBitmap(hdc, size, size)
        mem_dc.SelectObject(bmp)

        mem_dc.FillSolidRect((0, 0, size, size), 0x00000000)
        win32gui.DrawIconEx(
            mem_dc.GetSafeHdc(), 0, 0, hicon,
            size, size, 0, None, win32con.DI_NORMAL
        )

        bmp_info = bmp.GetInfo()
        bmp_str = bmp.GetBitmapBits(True)

        img = Image.frombuffer(
            "RGBA",
            (bmp_info["bmWidth"], bmp_info["bmHeight"]),
            bmp_str, "raw", "BGRA", 0, 1,
        )

        # Clean up GDI objects
        mem_dc.DeleteDC()
        hdc.DeleteDC()
        win32gui.ReleaseDC(0, win32gui.GetDC(0))
        win32gui.DestroyIcon(hicon)

        # Convert PIL → QPixmap
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        qimg = QImage.fromData(buf.getvalue())
        return QPixmap.fromImage(qimg).scaled(
            size, size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    except Exception:
        return None


def _default_icon(size: int) -> QPixmap:
    """Return a simple speaker SVG rendered to a QPixmap."""
    svg = f"""
    <svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 24 24">
      <rect width="24" height="24" rx="6" fill="#1c1f26"/>
      <path d="M3 9v6h4l5 5V4L7 9H3zm13.5 3c0-1.77-1.02-3.29-2.5-4.03v8.05c1.48-.73 2.5-2.25 2.5-4.02z"
            fill="#7c3aed"/>
    </svg>
    """.strip()
    px = QPixmap(size, size)
    px.fill(Qt.GlobalColor.transparent)
    from PyQt6.QtSvg import QSvgRenderer
    from PyQt6.QtCore import QByteArray
    from PyQt6.QtGui import QPainter
    renderer = QSvgRenderer(QByteArray(svg.encode()))
    painter = QPainter(px)
    renderer.render(painter)
    painter.end()
    return px
