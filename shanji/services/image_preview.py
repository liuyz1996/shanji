"""Bounded, in-memory preview of one explicitly offered local image."""
import base64
import os

from PySide6.QtCore import QBuffer, QIODevice, QSize, Qt
from PySide6.QtGui import QImage, QImageIOHandler, QImageReader, QPainter

from ..storage.references import (
    COPY_LIMIT, IMAGES, LocalFile, _MAX_EDGE, _MAX_PIXELS, _image_envelope, identity,
)

# Decoding a preview never opts the user into retaining an attachment.
MAX_SOURCE_BYTES = 32 * 1024 * 1024
PREVIEW_EDGE = 900


def _verify_handle(stream, source):
    info = os.fstat(stream.fileno())
    if (identity(info) != source.identity or info.st_size != source.size
            or info.st_mtime_ns != source.modified):
        raise ValueError("Source changed")


def _read_source(source):
    if not 0 < source.size <= MAX_SOURCE_BYTES or LocalFile.inspect(source.path) != source:
        raise ValueError("Invalid source")
    with source.path.open("rb") as stream:
        _verify_handle(stream, source)
        data = stream.read(source.size + 1)
        _verify_handle(stream, source)
    if len(data) != source.size:
        raise ValueError("Source changed")
    return data


def _decode(data, suffix):
    if not _image_envelope(suffix, data):
        raise ValueError("Invalid image")
    stream = QBuffer()
    stream.setData(data)
    stream.open(QIODevice.ReadOnly)
    fmt = b"jpeg" if suffix == ".jpg" else suffix[1:].encode("ascii")
    reader = QImageReader(stream, fmt)
    reader.setAutoDetectImageFormat(False)
    reader.setAutoTransform(True)
    if not reader.canRead():
        raise ValueError("Unsupported image")
    size = reader.size()
    if size.isEmpty() or max(size.width(), size.height()) > _MAX_EDGE:
        raise ValueError("Invalid dimensions")
    if size.width() * size.height() > _MAX_PIXELS:
        raise ValueError("Too many pixels")
    if reader.transformation() & QImageIOHandler.Transformation.TransformationRotate90:
        size.transpose()
    # Decode just the first frame. Supply no file name or path to image plugins.
    image = reader.read()
    if image.isNull() or image.size() != size:
        raise ValueError("Invalid pixels")
    return image


def _raster(image, edge):
    size = image.size()
    if max(size.width(), size.height()) > edge:
        size.scale(edge, edge, Qt.KeepAspectRatio)
        size = size.expandedTo(QSize(1, 1))
    # Draw only pixels into a fresh raster. Never re-emit EXIF/text/private chunks.
    dest = QImage(size, QImage.Format_ARGB32_Premultiplied)
    if dest.isNull():
        raise ValueError("Allocation failed")
    dest.fill(Qt.transparent)
    with QPainter(dest) as painter:
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        painter.drawImage(dest.rect(), image)
    target = QBuffer()
    target.open(QIODevice.WriteOnly)
    if not dest.save(target, "PNG"):
        raise ValueError("Encoding failed")
    return bytes(target.data())


def image_preview(source: LocalFile) -> dict:
    """Return a fresh, scaled PNG or an empty result. Caller controls token access."""
    if not isinstance(source, LocalFile):
        return {}
    suffix = source.path.suffix.lower()
    if suffix not in IMAGES:
        return {}
    try:
        image = _decode(_read_source(source), suffix)
        edge = PREVIEW_EDGE
        while edge:
            png = _raster(image, edge)
            if len(png) <= COPY_LIMIT:
                if LocalFile.inspect(source.path) != source:
                    return {}
                return {"url": "data:image/png;base64," + base64.b64encode(png).decode("ascii"),
                        "width": image.width(), "height": image.height()}
            edge //= 2
    except (OSError, ValueError, MemoryError, RuntimeError):
        pass
    return {}
