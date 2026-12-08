"""Own the optional Ollama process shipped alongside the frozen application."""
import os
import socket
import subprocess
import time
from contextlib import contextmanager, suppress

import engine


def local_worker_count():
    if os.name != "nt" or (os.cpu_count() or 1) < 2:
        return 1
    import ctypes
    from ctypes import wintypes

    class MemoryStatus(ctypes.Structure):
        # MEMORYSTATUSEX from the Windows API.
        _fields_ = [("length", wintypes.DWORD), ("load", wintypes.DWORD),
                    ("total_physical", ctypes.c_uint64), ("available_physical", ctypes.c_uint64),
                    ("total_page_file", ctypes.c_uint64), ("available_page_file", ctypes.c_uint64),
                    ("total_virtual", ctypes.c_uint64), ("available_virtual", ctypes.c_uint64),
                    ("available_extended_virtual", ctypes.c_uint64)]

    status = MemoryStatus(length=ctypes.sizeof(MemoryStatus))
    if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return 2 if status.available_physical >= 6 * 1024**3 else 1
    return 1


@contextmanager
def local_runtime(root):
    executable = root / "ollama" / "ollama.exe"
    if not executable.is_file():
        yield 1
        return
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    work = root / "data"
    work.mkdir(exist_ok=True)
    workers = local_worker_count()
    env = {
        **os.environ,
        "OLLAMA_HOST": f"127.0.0.1:{port}",
        "OLLAMA_MODELS": str(root / "models"),
        "OLLAMA_NO_CLOUD": "1",
        "OLLAMA_NUM_PARALLEL": str(workers),
        "USERPROFILE": str(work),
        "HOME": str(work),
    }
    engine.LOCAL = f"http://127.0.0.1:{port}"
    with (work / "ollama.log").open("ab") as log:
        process = subprocess.Popen([str(executable), "serve"], env=env, cwd=root,
                                   stdout=log, stderr=subprocess.STDOUT,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            yield workers
        finally:
            if process.poll() is None:
                subprocess.run(["taskkill.exe", "/pid", str(process.pid), "/t", "/f"],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                with suppress(subprocess.TimeoutExpired):
                    process.wait(timeout=10)


def models():
    for _ in range(40):
        try:
            return engine.request("/api/tags").get("models", [])
        except OSError:
            time.sleep(0.25)
    raise ConnectionError("Brak połączenia z lokalną Ollamą.")
