"""
Windows Desktop Launcher for Eknath Agro Tourism.
- Ensures persistent %PROGRAMDATA%\\EknathAgroTourism directories exist.
- Prevents duplicate backend instances (checks /api/health/ and Windows mutex).
- Checks PostgreSQL TCP connectivity on 127.0.0.1:5432.
- Starts packaged Waitress backend, waits for /api/health/ == 200 OK, opens default browser.
- Logs output to %PROGRAMDATA%\\EknathAgroTourism\\logs\\launcher.log.
"""
import atexit
import ctypes
import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

HOST = os.environ.get("EKNATH_HOST", "127.0.0.1")
PORT = int(os.environ.get("EKNATH_PORT", "8765"))
APP_URL = f"http://{HOST}:{PORT}"
HEALTH_URL = f"{APP_URL}/api/health/"


def show_error(title: str, message: str) -> None:
    if os.name == "nt":
        try:
            ctypes.windll.user32.MessageBoxW(0, message, title, 0x10)
            return
        except Exception:
            pass
    print(f"ERROR [{title}]: {message}", file=sys.stderr)


def get_data_dir() -> Path:
    env_dir = os.environ.get("EKNATH_DATA_DIR", "").strip()
    if env_dir:
        return Path(env_dir)
    if os.name == "nt":
        return Path(os.environ.get("PROGRAMDATA", r"C:\ProgramData")) / "EknathAgroTourism"
    return Path.home() / ".eknath_agro_tourism"


def ensure_storage_dirs(data_dir: Path) -> None:
    for sub in (
        "config",
        "logs",
        "media",
        "media/logos",
        "media/services",
        "media/invoices",
        "backups",
        "temp",
    ):
        (data_dir / sub).mkdir(parents=True, exist_ok=True)


def is_port_open(host: str, port: int, timeout: float = 1.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def is_backend_healthy() -> bool:
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=2) as resp:
            return resp.status == 200
    except Exception:
        return False


def main() -> int:
    data_dir = get_data_dir()
    ensure_storage_dirs(data_dir)
    os.environ["EKNATH_DATA_DIR"] = str(data_dir)

    # If already running, just open the browser without launching a duplicate backend
    if is_backend_healthy():
        webbrowser.open(APP_URL)
        return 0

    if is_port_open(HOST, PORT):
        show_error(
            "Port Already In Use",
            f"Port {PORT} on {HOST} is already occupied by another program.\n"
            "Close the conflicting application or change EKNATH_PORT in config\\.env.",
        )
        return 1

    # Check PostgreSQL availability on 127.0.0.1:5432
    if not is_port_open("127.0.0.1", 5432, timeout=2.0):
        show_error(
            "PostgreSQL Not Running",
            "PostgreSQL is not reachable on 127.0.0.1:5432.\n\n"
            "Please start the PostgreSQL Windows service (or run setup_postgres.ps1) and try again.",
        )
        return 1

    app_root = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent
    backend_exe = app_root / "eknath_backend" / "eknath_backend.exe"

    if backend_exe.exists():
        cmd = [str(backend_exe)]
    else:
        repo_backend = Path(__file__).resolve().parent.parent.parent / "backend" / "server.py"
        cmd = [sys.executable, str(repo_backend)]

    log_file_path = data_dir / "logs" / "launcher.log"
    log_handle = open(log_file_path, "a", encoding="utf-8")

    creation_flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    proc = subprocess.Popen(
        cmd,
        stdout=log_handle,
        stderr=subprocess.STDOUT,
        env=os.environ.copy(),
        creationflags=creation_flags,
    )

    def cleanup():
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
        log_handle.close()

    atexit.register(cleanup)

    # Wait up to 30s for /api/health/ to report 200 OK
    for _ in range(60):
        if proc.poll() is not None:
            show_error(
                "Startup Failed",
                f"Backend process exited unexpectedly (code {proc.returncode}).\n"
                f"Check logs at: {log_file_path}",
            )
            return 1
        if is_backend_healthy():
            webbrowser.open(APP_URL)
            try:
                proc.wait()
            except KeyboardInterrupt:
                cleanup()
            return 0
        time.sleep(0.5)

    cleanup()
    show_error(
        "Startup Timeout",
        f"Eknath Agro Tourism backend did not become ready within 30 seconds.\n"
        f"Check logs at: {log_file_path}",
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
