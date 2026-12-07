"""Own the optional Ollama process shipped alongside the frozen application."""
import os
import socket
import subprocess
import time
from contextlib import contextmanager, suppress

import engine


@contextmanager
def local_runtime(root):
    executable = root / "ollama" / "ollama.exe"
    if not executable.is_file():
        yield
        return
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    work = root / "data"
    work.mkdir(exist_ok=True)
    env = {
        **os.environ,
        "OLLAMA_HOST": f"127.0.0.1:{port}",
        "OLLAMA_MODELS": str(root / "models"),
        "OLLAMA_NO_CLOUD": "1",
        "USERPROFILE": str(work),
        "HOME": str(work),
    }
    engine.LOCAL = f"http://127.0.0.1:{port}"
    with (work / "ollama.log").open("ab") as log:
        process = subprocess.Popen([str(executable), "serve"], env=env, cwd=root,
                                   stdout=log, stderr=subprocess.STDOUT,
                                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            yield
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
