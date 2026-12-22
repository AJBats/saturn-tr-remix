"""Files several checkouts share by hard links (packed levels, the videos, their track of a disc). They are read-only, which
all the names of a file have in common: whatever opens one to write over it, an older branch's tool too, stops with an
error, and no other checkout's copy changes under it. These put a new file in a shared one's place, or take a name away,
and leave the other names as they are, still read-only.
"""
import ctypes
import os
import stat


def lock(path):
    os.chmod(path, stat.S_IREAD)


def locked(path):
    return os.path.lexists(path) and not os.lstat(path).st_mode & stat.S_IWRITE


def discard(path):
    """Takes one name of a file away, a read-only file's as well (Windows' own way refuses that; clearing the mark first
    would clear it for all the file's names)."""
    if os.name != 'nt' or not locked(path):
        os.unlink(path)
        return
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateFileW.restype = ctypes.c_void_p
    k.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32,
                              ctypes.c_uint32, ctypes.c_void_p]
    k.SetFileInformationByHandle.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    # DELETE; shared for all; OPEN_EXISTING; the link itself, not what it points at
    handle = k.CreateFileW(os.path.abspath(path), 0x00010000, 7, None, 3, 0x00200000, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    flags = ctypes.c_uint32(0x1 | 0x2 | 0x10)       # FileDispositionInfoEx: delete, at once, though read-only
    done = k.SetFileInformationByHandle(handle, 21, ctypes.byref(flags), 4)
    error = ctypes.get_last_error()
    k.CloseHandle(handle)
    if not done:
        raise ctypes.WinError(error)


def put(temp, path):
    """os.replace(temp, path), for a read-only path as well."""
    if locked(path):
        discard(path)
    os.replace(temp, path)
