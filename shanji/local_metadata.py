"""Win32 fixed-volume metadata adapter. No shell, icon extraction or input hooks."""
import ctypes as c
import os
import re
import stat
from ctypes import wintypes as w
from pathlib import Path

_kernel = c.WinDLL("kernel32", use_last_error=True)
query_device = _kernel.QueryDosDeviceW
query_device.argtypes = (w.LPCWSTR, w.LPWSTR, w.DWORD)
query_device.restype = w.DWORD
drive_type = _kernel.GetDriveTypeW
drive_type.argtypes = (w.LPCWSTR,)
drive_type.restype = w.UINT


def local_info(path, query_device=query_device, drive_type=drive_type):
    """Reject UNC, substitutions, network mappings and reparse points before use."""
    if not re.fullmatch(r"[a-zA-Z]:\\", path.anchor) or len(str(path)) >= 260:
        return False
    if "%" in str(path) or ".." in path.parts or os.path.isreserved(path):
        return False
    device = c.create_unicode_buffer(1024)
    if not query_device(path.drive, device, len(device)):
        return False
    if not re.fullmatch(r"\\Device\\HarddiskVolume\d+", device.value, re.IGNORECASE):
        return False
    if drive_type(path.anchor) != 3:  # DRIVE_FIXED
        return False
    parent = Path(path.anchor)
    for part in path.parts[1:]:
        parent /= part
        info = parent.lstat()
        if info.st_file_attributes & (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_OFFLINE):
            return False
    return info if len(path.parts) > 1 else None
