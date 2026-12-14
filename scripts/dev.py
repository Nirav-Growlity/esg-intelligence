"""`just dev`: services in Docker, Django and Vite on this machine. Ctrl-C stops both.

The env vars come from dev.env, loaded by just.
"""

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(*args: str, cwd: Path = ROOT) -> None:
    subprocess.run(args, cwd=cwd, check=True)


def start(*args: str, cwd: Path) -> subprocess.Popen[bytes]:
    # Own process group, so stop() can end each child's whole tree.
    if sys.platform == "win32":
        return subprocess.Popen(args, cwd=cwd, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    return subprocess.Popen(args, cwd=cwd, start_new_session=True)


def stop(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True, check=False
        )
    else:
        os.killpg(process.pid, signal.SIGTERM)
    process.wait()


def main() -> None:
    run("docker", "compose", "up", "-d", "--wait", "postgres")
    run("docker", "compose", "up", "-d", "mailpit", "rustfs", "gotenberg")
    run("uv", "run", "--project", "backend", "python", "scripts/migrations.py", "migrate")
    children = [
        start("uv", "run", "python", "manage.py", "runserver", "8000", cwd=ROOT / "backend"),
        start("bun", "run", "dev", cwd=ROOT / "frontend"),
    ]
    print("API http://localhost:8000  ·  App http://localhost:5173  ·  Mail http://localhost:8025")
    try:
        while all(child.poll() is None for child in children):
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        for child in children:
            stop(child)


if __name__ == "__main__":
    main()
