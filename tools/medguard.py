"""Every Mednafen a script starts ends with the script, and has a life.

    guard(proc, name, life=LIFE)        (capture.Mednafen and trace.py call it)
    python -I tools/medguard.py         every Mednafen running: before a soak, or when the PC is slow

guard also turns off the throttling Windows gives a program whose window is hidden (full_speed).

Start Mednafen through capture.Mednafen, never a Popen of its own.

proc (a Popen of Mednafen) is tied to this Python process: when it ends, however
it ends (done, an exception, killed from outside), Windows stops proc too (a job
object that kills what it holds once its last handle closes, the handle ours).
And once proc has run life seconds it is stopped and a line says so on stderr: a
script stuck in a loop that keeps sending it commands can't keep it going for
hours, a core gone. The script's next command then fails at once
(capture.Mednafen.send sees it gone: ended(proc)).

life: the most the run can take, LIFE (2 hours) unless the tool knows it runs
longer (the whole-game soaks pass their own). None: neither guard, for a window
a person plays in, which stays open after the script that opened it has ended.
"""
import ctypes
import os
import sys
import threading

LIFE = 2 * 3600

_jobs = []      # the jobs' handles, open as long as this process runs


def _tie(proc):
    """proc stopped by Windows when this process ends."""
    from ctypes import wintypes
    k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    k32.CreateJobObjectW.restype = wintypes.HANDLE
    k32.CreateJobObjectW.argtypes = (ctypes.c_void_p, wintypes.LPCWSTR)
    k32.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    k32.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)

    class Basic(ctypes.Structure):
        _fields_ = [('PerProcessUserTimeLimit', ctypes.c_int64), ('PerJobUserTimeLimit', ctypes.c_int64),
                    ('LimitFlags', wintypes.DWORD), ('MinimumWorkingSetSize', ctypes.c_size_t),
                    ('MaximumWorkingSetSize', ctypes.c_size_t), ('ActiveProcessLimit', wintypes.DWORD),
                    ('Affinity', ctypes.c_size_t), ('PriorityClass', wintypes.DWORD),
                    ('SchedulingClass', wintypes.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [('BasicLimitInformation', Basic), ('IoInfo', ctypes.c_uint64 * 6),
                    ('ProcessMemoryLimit', ctypes.c_size_t), ('JobMemoryLimit', ctypes.c_size_t),
                    ('PeakProcessMemoryUsed', ctypes.c_size_t), ('PeakJobMemoryUsed', ctypes.c_size_t)]

    JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
    JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
    job = k32.CreateJobObjectW(None, None)
    info = Extended()
    info.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not job or not k32.SetInformationJobObject(job, JOB_OBJECT_EXTENDED_LIMIT_INFORMATION, ctypes.byref(info),
                                                  ctypes.sizeof(info)) \
            or not k32.AssignProcessToJobObject(job, proc._handle):
        proc.kill()
        sys.exit(f'Mednafen could not be tied to this script (Windows error {ctypes.get_last_error()}): stopped it')
    _jobs.append(job)


def _expire(proc, name, life):
    if proc.poll() is None:
        span = f'{life / 3600:g} h' if life >= 3600 else f'{life} s'
        print(f'Mednafen {name} ran past its life of {span}: stopped it (medguard.py)', file=sys.stderr, flush=True)
        proc.expired = True     # ended for its caller now, though Windows may take a while to finish it off
        proc.kill()


def ended(proc):
    """Whether proc has exited or been stopped for its life."""
    return proc.poll() is not None or getattr(proc, 'expired', False)


def full_speed(proc=None):
    """Windows' power throttling off for proc (None: this process itself). A program with no window showing otherwise
    runs at a low clock on the slow cores, and its waits of 1 ms take up to 16 (a hidden Mednafen: two to two and a half
    times as slow)."""
    class State(ctypes.Structure):
        _fields_ = [('Version', ctypes.c_ulong), ('ControlMask', ctypes.c_ulong), ('StateMask', ctypes.c_ulong)]

    POWER_THROTTLING, EXECUTION_SPEED, IGNORE_TIMER_RESOLUTION = 4, 1, 4
    handle = int(proc._handle) if proc else -1      # -1: this process, as GetCurrentProcess gives it
    for flags in (EXECUTION_SPEED | IGNORE_TIMER_RESOLUTION, EXECUTION_SPEED):      # Windows 10 knows only the first
        state = State(1, flags, 0)
        if ctypes.windll.kernel32.SetProcessInformation(ctypes.c_void_p(handle), POWER_THROTTLING,
                                                        ctypes.byref(state), ctypes.sizeof(state)):
            break
    else:
        print('Mednafen stays throttled by Windows: it will run slowly', file=sys.stderr, flush=True)


def guard(proc, name, life=LIFE):
    if os.name == 'nt':
        full_speed(proc)
    if life is None:
        return
    if os.name == 'nt':
        _tie(proc)
    timer = threading.Timer(life, _expire, (proc, name, life))
    timer.daemon = True
    timer.start()


def running():
    """Every Mednafen on this PC: its process id, start, CPU seconds, automation folder, and whether its parent lives."""
    import json
    import subprocess
    ps = ("$all = @{}; Get-CimInstance Win32_Process | ForEach-Object { $all[[int]$_.ProcessId] = 1 }; "
          "Get-CimInstance Win32_Process -Filter \"Name='mednafen.exe'\" | ForEach-Object { [pscustomobject]@{ "
          "pid = $_.ProcessId; start = $_.CreationDate.ToString('yyyy-MM-dd HH:mm'); "
          "cpu = [int](($_.KernelModeTime + $_.UserModeTime) / 1e7); line = $_.CommandLine; "
          "parent = [bool]$all[[int]$_.ParentProcessId] } } | ConvertTo-Json")
    out = subprocess.run(['powershell.exe', '-NoProfile', '-Command', ps], capture_output=True, text=True).stdout
    rows = json.loads(out) if out.strip() else []
    return rows if isinstance(rows, list) else [rows]


if __name__ == '__main__':
    # python -I tools/medguard.py: the Mednafens running, before a soak or when the PC is slow
    import re
    for r in running():
        ipc = re.search(r'--automation\s+(\S+)', r['line'] or '')
        flag = '  its script has ended: a window left open, or left behind' if ipc and not r['parent'] else ''
        print(f"{r['pid']:6} started {r['start']}  cpu {r['cpu'] / 3600:5.1f} h"
              f"  {os.path.basename(ipc.group(1)) if ipc else '(no automation)'}{flag}")
