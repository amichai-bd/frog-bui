"""Subprocess execution with verified whole-tree timeout cleanup."""

from __future__ import annotations

import os
import signal
import subprocess
from pathlib import Path
from typing import Callable, Optional


CleanupCallback = Callable[[subprocess.Popen], dict]


def terminate_process_tree(process: subprocess.Popen) -> dict:
    """Terminate a native process tree and report whether cleanup completed."""
    messages: list[str] = []
    cleanup_ok = False
    if os.name == "nt":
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
            cleanup_ok = process.poll() is not None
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
    cleanup_ok = cleanup_ok and process.poll() is not None
    return {"ok": cleanup_ok, "output": "\n".join(item for item in messages if item)}


def run_command(
    command: list[str],
    cwd: Path,
    timeout: float,
    timeout_cleanup: Optional[CleanupCallback] = None,
) -> dict:
    """Run one command and fail explicitly if timeout cleanup is unverified."""
    process: Optional[subprocess.Popen] = None
    try:
        popen_options = {
            "cwd": cwd,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
            "text": True,
        }
        if os.name == "nt":
            popen_options["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            popen_options["start_new_session"] = True
        process = subprocess.Popen(command, **popen_options)
        output, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        assert process is not None
        partial_output = exc.output or ""
        if isinstance(partial_output, bytes):
            partial_output = partial_output.decode(errors="replace")
        cleanup = (timeout_cleanup or terminate_process_tree)(process)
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
    return {
        "command": command,
        "ok": process.returncode == 0,
        "returncode": process.returncode,
        "output": output,
    }
