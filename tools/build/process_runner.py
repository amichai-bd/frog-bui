"""Subprocess execution with verified whole-tree timeout cleanup."""

from __future__ import annotations

import os
import signal
import subprocess
import time
from pathlib import Path
from typing import Optional


if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
    _JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION = 1
    _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
    _CREATE_SUSPENDED = 0x00000004

    class _IoCounters(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_ulonglong),
            ("WriteOperationCount", ctypes.c_ulonglong),
            ("OtherOperationCount", ctypes.c_ulonglong),
            ("ReadTransferCount", ctypes.c_ulonglong),
            ("WriteTransferCount", ctypes.c_ulonglong),
            ("OtherTransferCount", ctypes.c_ulonglong),
        ]

    class _BasicLimitInformation(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_longlong),
            ("PerJobUserTimeLimit", ctypes.c_longlong),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class _ExtendedLimitInformation(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", _BasicLimitInformation),
            ("IoInfo", _IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    class _BasicAccountingInformation(ctypes.Structure):
        _fields_ = [
            ("TotalUserTime", ctypes.c_longlong),
            ("TotalKernelTime", ctypes.c_longlong),
            ("ThisPeriodTotalUserTime", ctypes.c_longlong),
            ("ThisPeriodTotalKernelTime", ctypes.c_longlong),
            ("TotalPageFaultCount", wintypes.DWORD),
            ("TotalProcesses", wintypes.DWORD),
            ("ActiveProcesses", wintypes.DWORD),
            ("TotalTerminatedProcesses", wintypes.DWORD),
        ]

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _ntdll = ctypes.WinDLL("ntdll", use_last_error=True)
    _kernel32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    _kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    _kernel32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD
    ]
    _kernel32.SetInformationJobObject.restype = wintypes.BOOL
    _kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
    _kernel32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    _kernel32.TerminateJobObject.restype = wintypes.BOOL
    _kernel32.QueryInformationJobObject.argtypes = [
        wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD,
        wintypes.LPVOID,
    ]
    _kernel32.QueryInformationJobObject.restype = wintypes.BOOL
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel32.CloseHandle.restype = wintypes.BOOL
    _ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]
    _ntdll.NtResumeProcess.restype = wintypes.LONG


class _WindowsJob:
    """Own one Windows Job Object whose close terminates every descendant."""

    def __init__(self) -> None:
        self.handle = None
        if os.name != "nt":
            return
        self.handle = _kernel32.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        information = _ExtendedLimitInformation()
        information.BasicLimitInformation.LimitFlags = (
            _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        )
        if not _kernel32.SetInformationJobObject(
            self.handle,
            _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
            ctypes.byref(information),
            ctypes.sizeof(information),
        ):
            error = ctypes.WinError(ctypes.get_last_error())
            self.close()
            raise error

    def assign_and_resume(self, process: subprocess.Popen) -> None:
        process_handle = wintypes.HANDLE(int(process._handle))
        if not _kernel32.AssignProcessToJobObject(self.handle, process_handle):
            raise ctypes.WinError(ctypes.get_last_error())
        status = _ntdll.NtResumeProcess(process_handle)
        if status != 0:
            raise OSError(
                f"NtResumeProcess failed with status 0x{status & 0xffffffff:08x}"
            )

    def terminate(self) -> bool:
        return bool(_kernel32.TerminateJobObject(self.handle, 1))

    def active_processes(self) -> Optional[int]:
        information = _BasicAccountingInformation()
        if not _kernel32.QueryInformationJobObject(
            self.handle,
            _JOB_OBJECT_BASIC_ACCOUNTING_INFORMATION,
            ctypes.byref(information),
            ctypes.sizeof(information),
            None,
        ):
            return None
        return int(information.ActiveProcesses)

    def close(self) -> None:
        if self.handle:
            _kernel32.CloseHandle(self.handle)
            self.handle = None


def _wait_for_empty_job(job: _WindowsJob, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        active = job.active_processes()
        if active == 0:
            return True
        if active is None:
            return False
        time.sleep(0.01)
    return job.active_processes() == 0


def terminate_process_tree(
    process: subprocess.Popen, windows_job: Optional[_WindowsJob] = None
) -> dict:
    """Terminate a native process tree and report whether cleanup completed."""
    messages: list[str] = []
    cleanup_ok = False
    if os.name == "nt" and windows_job is not None:
        cleanup_ok = windows_job.terminate()
        if not cleanup_ok:
            messages.append("Windows Job Object termination failed")
    elif os.name == "nt":
        try:
            result = subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=30,
                check=False,
            )
            if result.stdout:
                messages.append(result.stdout.strip())
            cleanup_ok = result.returncode == 0
        except (OSError, subprocess.TimeoutExpired) as exc:
            messages.append(f"process-tree termination failed: {exc}")
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
            cleanup_ok = True
        except ProcessLookupError:
            cleanup_ok = True
        except OSError as exc:
            messages.append(f"process-tree termination failed: {exc}")

    if process.poll() is None:
        try:
            process.kill()
        except OSError as exc:
            messages.append(f"direct-process termination failed: {exc}")
    try:
        remaining_output, _ = process.communicate(timeout=30)
        if remaining_output:
            messages.append(remaining_output.strip())
    except subprocess.TimeoutExpired:
        messages.append("process output pipe did not close after termination")
        cleanup_ok = False
    if os.name == "nt" and windows_job is not None:
        cleanup_ok = cleanup_ok and _wait_for_empty_job(windows_job)
    cleanup_ok = cleanup_ok and process.poll() is not None
    return {"ok": cleanup_ok, "output": "\n".join(item for item in messages if item)}


def run_command(command: list[str], cwd: Path, timeout: float) -> dict:
    """Run one command and fail explicitly if timeout cleanup is unverified."""
    process: Optional[subprocess.Popen] = None
    windows_job: Optional[_WindowsJob] = None
    try:
        popen_options = {
            "cwd": cwd,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "text": True,
        }
        if os.name == "nt":
            windows_job = _WindowsJob()
            popen_options["creationflags"] = (
                subprocess.CREATE_NEW_PROCESS_GROUP | _CREATE_SUSPENDED
            )
        else:
            popen_options["start_new_session"] = True
        process = subprocess.Popen(command, **popen_options)
        if windows_job is not None:
            try:
                windows_job.assign_and_resume(process)
            except OSError:
                process.kill()
                process.wait(timeout=30)
                raise
        try:
            output, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            partial_output = exc.output or ""
            if isinstance(partial_output, bytes):
                partial_output = partial_output.decode(errors="replace")
            cleanup = terminate_process_tree(process, windows_job)
            output = "\n".join(
                item for item in (
                    f"command timed out after {timeout} seconds",
                    partial_output.strip(),
                    cleanup.get("output", "").strip(),
                    "timeout cleanup could not be verified"
                    if not cleanup.get("ok") else "",
                ) if item
            )
            return {
                "command": command,
                "ok": False,
                "returncode": None,
                "timed_out": True,
                "cleanup_ok": bool(cleanup.get("ok")),
                "output": output,
            }
    except OSError as exc:
        return {
            "command": command,
            "ok": False,
            "returncode": None,
            "output": str(exc),
        }
    finally:
        if windows_job is not None:
            windows_job.close()
    return {
        "command": command,
        "ok": process.returncode == 0,
        "returncode": process.returncode,
        "output": output,
    }
