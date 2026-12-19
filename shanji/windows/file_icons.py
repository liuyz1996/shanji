"""Read icon resources without executing a program or resolving a shell link."""
import ctypes as c
from ctypes import wintypes as w
import os
from pathlib import Path
import re
import stat
import struct

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage

from .native import bind, kernel, user

_LINK_HEADER = bytes.fromhex("4c000000 01140200 00000000 c0000000 00000046")
_MAX_LINK = 256 * 1024
_SIZE = 64
_device = bind(kernel, "QueryDosDeviceW", w.DWORD, w.LPCWSTR, w.LPWSTR, w.DWORD)
_drive_type = bind(kernel, "GetDriveTypeW", w.UINT, w.LPCWSTR)
_destroy = bind(user, "DestroyIcon", w.BOOL, w.HICON)
_extract = (bind(user, "PrivateExtractIconsW", w.UINT, w.LPCWSTR, c.c_int, c.c_int,
                 c.c_int, c.POINTER(w.HICON), c.POINTER(w.UINT), w.UINT, w.UINT)
            if hasattr(user, "PrivateExtractIconsW") else None)


def local_info(path):
    """Reject UNC, substitutions, network mappings and reparse points before use."""
    if not re.fullmatch(r"[a-zA-Z]:\\", path.anchor) or len(str(path)) >= 260:
        return False
    if "%" in str(path) or ".." in path.parts or os.path.isreserved(path):
        return False
    device = c.create_unicode_buffer(1024)
    if not _device(path.drive, device, len(device)):
        return False
    if not re.fullmatch(r"\\Device\\HarddiskVolume\d+", device.value, re.I):
        return False
    if _drive_type(path.anchor) != 3:  # DRIVE_FIXED
        return False
    parent = Path(path.anchor)
    for part in path.parts[1:]:
        parent /= part
        info = parent.lstat()
        if info.st_file_attributes & (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_OFFLINE):
            return False
    return info if len(path.parts) > 1 else None


def _local(path):
    info = local_info(path)
    return bool(info and stat.S_ISREG(info.st_mode))


def _link_target(info):
    """MS-SHLLINK 2.3. Only accept a local absolute base with an empty suffix."""
    _, header, flags, _, base, _, suffix = struct.unpack_from("<7I", info)
    if flags != 1 or header not in (28, 36):
        return ""
    width = 1
    if header == 36:
        wide_base, wide_suffix = struct.unpack_from("<II", info, 28)
        if wide_base and wide_suffix:
            base, suffix, width = wide_base, wide_suffix, 2
    if not (header <= base < len(info) and header <= suffix <= len(info) - width):
        return ""
    terminator = bytes(width)
    if info[suffix:suffix + width] != terminator:
        return ""
    for end in range(base, min(len(info), base + 260 * width), width):
        if info[end:end + width] == terminator:
            return info[base:end].decode("utf-16-le" if width == 2 else "mbcs")
    return ""


def _link_resources(data):
    """Skip ID lists and arguments. Never ask the shell to find a missing target."""
    if len(data) > _MAX_LINK or len(data) < 76 or not data.startswith(_LINK_HEADER):
        return
    flags, = struct.unpack_from("<I", data, 20)
    index, = struct.unpack_from("<i", data, 56)
    pos = 76
    if flags & 1:
        pos += 2 + struct.unpack_from("<H", data, pos)[0]
    info = b""
    if flags & 2:
        size, = struct.unpack_from("<I", data, pos)
        if size < 28 or pos + size > len(data):
            return
        info = data[pos:pos + size]
        pos += size
    if flags & 0x40:  # HasIconLocation. StringData 2.4 uses counted strings.
        wide = bool(flags & 0x80)
        for bit in (4, 8, 16, 32, 64):
            if flags & bit:
                count, = struct.unpack_from("<H", data, pos)
                pos += 2
                end = pos + count * (2 if wide else 1)
                if end > len(data):
                    return
                if bit == 64 and 0 < count < 260:
                    yield data[pos:end].decode("utf-16-le" if wide else "mbcs").strip('"'), index
                pos = end
    if info:
        yield _link_target(info), 0


def _png(path, index):
    if not callable(_extract) or not -65535 <= index <= 65535:
        return b""
    return _extract_png(_extract, path, index)


def _extract_png(extract, path, index):
    """Own the native handle until its pixels have been copied to a PNG."""
    handle = w.HICON()
    try:
        if extract(str(path), index, _SIZE, _SIZE, c.byref(handle), None, 1, 0) != 1 or not handle:
            return b""
        image = QImage.fromHICON(handle.value)
        if image.isNull():
            return b""
        if image.width() != _SIZE or image.height() != _SIZE:
            image = image.scaled(_SIZE, _SIZE)
        buffer = QBuffer()
        if buffer.open(QIODevice.WriteOnly) and image.save(buffer, "PNG"):
            return bytes(buffer.data())
        return b""
    finally:
        if handle:
            _destroy(handle)


def icon_png(path: Path) -> bytes:
    """Return an in-memory PNG for a validated attachment copy, or use the UI fallback."""
    try:
        ext = path.suffix.lower()
        if ext not in {".lnk", ".exe", ".ico"} or not _local(path):
            return b""
        if ext != ".lnk":
            return _png(path, 0)
        with path.open("rb") as stream:
            data = stream.read(_MAX_LINK + 1)
        for location, index in _link_resources(data):
            try:
                resource = Path(location)
                if resource.suffix.lower() in {".exe", ".dll", ".ico"} and _local(resource):
                    png = _png(resource, index)
                    if png:
                        return png
            except (ValueError, OSError):
                continue
    except (OSError, ValueError, struct.error):
        pass
    return b""
