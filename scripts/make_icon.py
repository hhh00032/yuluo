"""Render assets/app_icon.svg into PNG sizes and a Windows .ico using Qt + Pillow."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PIL import Image
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QSize, Qt
    from PySide6.QtGui import QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    app = QGuiApplication(sys.argv[:1])  # noqa: F841 - must stay alive while rendering
    svg = ROOT / "assets" / "app_icon.svg"
    out_ico = ROOT / "assets" / "app_icon.ico"
    out_png = ROOT / "assets" / "app_icon_256.png"
    renderer = QSvgRenderer(str(svg))
    if not renderer.isValid():
        raise SystemExit(f"无法读取 SVG：{svg}")

    images: list[Image.Image] = []
    for size in (16, 24, 32, 48, 64, 128, 256):
        image = QImage(QSize(size, size), QImage.Format.Format_ARGB32)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        renderer.render(painter)
        painter.end()
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(buffer, "PNG")
        data = bytes(buffer.data())
        buffer.close()
        if size == 256:
            out_png.write_bytes(data)
        import io

        png = Image.open(io.BytesIO(data)).convert("RGBA")
        images.append(png)

    # Pillow writes each size as a proper multi-resolution icon entry.
    largest = images[-1]
    largest.save(out_ico, format="ICO", sizes=[(im.width, im.height) for im in images], append_images=images[:-1])
    print(f"icon written: {out_ico} ({out_ico.stat().st_size} bytes), preview: {out_png}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
