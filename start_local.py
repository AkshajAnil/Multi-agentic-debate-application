import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIR = ROOT / "frontend"
PYTHON = BACKEND_DIR / ".venv" / "Scripts" / "python.exe"


def find_npm() -> str:
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if npm is None:
        raise RuntimeError("npm was not found on PATH. Install Node.js first.")
    return npm


def check_paths() -> None:
    if not PYTHON.exists():
        raise RuntimeError(
            f"Backend virtual environment not found at {PYTHON}.\n"
            "Run: cd backend && python -m venv .venv && "
            r".\.venv\Scripts\python.exe -m pip install -r requirements.txt"
        )

    if not (FRONTEND_DIR / "node_modules").exists():
        raise RuntimeError(
            "Frontend dependencies not found.\n"
            "Run: cd frontend && npm.cmd install"
        )


def start_process(name: str, command: list[str], cwd: Path) -> subprocess.Popen:
    print(f"Starting {name}...")
    process = subprocess.Popen(command, cwd=str(cwd))
    print(f"{name} PID: {process.pid}")
    return process


def stop_process(process: subprocess.Popen, name: str) -> None:
    if process.poll() is not None:
        return

    print(f"Stopping {name}...")
    if sys.platform.startswith("win"):
        process.terminate()
    else:
        process.send_signal(signal.SIGTERM)

    try:
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        process.kill()


def main() -> int:
    check_paths()
    npm = find_npm()

    backend = start_process(
        "FastAPI backend",
        [
            str(PYTHON),
            "-m",
            "uvicorn",
            "app.main:app",
            "--reload",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ],
        BACKEND_DIR,
    )

    frontend = start_process(
        "Next.js frontend",
        [
            npm,
            "run",
            "dev",
            "--",
            "--hostname",
            "127.0.0.1",
            "--port",
            "3000",
        ],
        FRONTEND_DIR,
    )

    print("")
    print("Local app is starting:")
    print("  Backend:  http://localhost:8000")
    print("  Frontend: http://localhost:3000")
    print("")
    print("Press Ctrl+C to stop both.")

    try:
        while True:
            backend_code = backend.poll()
            frontend_code = frontend.poll()

            if backend_code is not None:
                print(f"FastAPI backend exited with code {backend_code}.")
                return backend_code

            if frontend_code is not None:
                print(f"Next.js frontend exited with code {frontend_code}.")
                return frontend_code

            time.sleep(1)
    except KeyboardInterrupt:
        print("")
        print("Stopping local app...")
        return 0
    finally:
        stop_process(frontend, "Next.js frontend")
        stop_process(backend, "FastAPI backend")


if __name__ == "__main__":
    raise SystemExit(main())
