# SPDX-License-Identifier: GPL-3.0-or-later
"""12.0: „Pokaż w folderze” — otwiera Eksplorator Windows z podświetlonymi plikami."""
import os
import subprocess
import sys
from pathlib import Path


def _select_windows(folder, files):
    import ctypes
    from ctypes import wintypes

    shell32 = ctypes.windll.shell32
    ole32 = ctypes.windll.ole32
    shell32.SHParseDisplayName.argtypes = [wintypes.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p),
                                           wintypes.ULONG, ctypes.POINTER(wintypes.ULONG)]
    shell32.SHOpenFolderAndSelectItems.argtypes = [ctypes.c_void_p, wintypes.UINT,
                                                   ctypes.POINTER(ctypes.c_void_p), wintypes.DWORD]
    ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    ole32.CoInitialize(None)

    def pidl(path):
        value = ctypes.c_void_p()
        result = shell32.SHParseDisplayName(str(path), None, ctypes.byref(value), 0, None)
        if result != 0 or not value.value:
            raise OSError(f"SHParseDisplayName {result:#x}")
        return value

    owned = []
    try:
        parent = pidl(folder)
        owned.append(parent)
        items = []
        for path in files:
            item = pidl(path)
            owned.append(item)
            items.append(item.value)
        array = (ctypes.c_void_p * len(items))(*items)
        result = shell32.SHOpenFolderAndSelectItems(parent, len(items), array, 0)
        if result != 0:
            raise OSError(f"SHOpenFolderAndSelectItems {result:#x}")
    finally:
        for item in owned:
            ole32.CoTaskMemFree(item)


def show_in_folder(paths):
    """Otwiera folder pierwszego pliku i podświetla wszystkie podane pliki z tego folderu.
    Zwraca liczbę podświetlonych plików (0, gdy nic nie istnieje)."""
    files = [Path(p) for p in paths if p and Path(p).is_file()]
    if not files:
        return 0
    folder = files[0].parent
    files = [p for p in files if p.parent == folder]
    if sys.platform == "win32":
        try:
            _select_windows(folder, files)
            return len(files)
        except Exception:
            subprocess.Popen(["explorer", "/select,", str(files[0])])
            return 1
    opener = "open" if sys.platform == "darwin" else "xdg-open"
    subprocess.Popen([opener, str(folder)])
    return len(files)
