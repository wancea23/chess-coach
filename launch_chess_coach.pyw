"""Silent Windows launcher for Chess Coach using pythonw (no WSH/VBScript)."""
import ctypes
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import webbrowser

URL = "http://127.0.0.1:8765"
HEALTH_URL = URL + "/api/config"


def is_up(timeout=1.0):
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=timeout) as r:
            return r.status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def show_error(msg):
    if sys.platform == "win32":
        ctypes.windll.user32.MessageBoxW(0, msg, "Chess Coach", 0x10)
    else:
        print(msg, file=sys.stderr)


def main():
    no_open = "--no-open" in sys.argv[1:]
    if is_up():
        if not no_open:
            webbrowser.open(URL)
        return 0

    script_dir = os.path.dirname(os.path.abspath(__file__))
    cand = re.sub(r"pythonw\.exe$", "python.exe", sys.executable, flags=re.I)
    py_exe = cand if os.path.isfile(cand) else sys.executable
    app_py = os.path.join(script_dir, "app.py")
    log_path = os.path.join(tempfile.gettempdir(), "chess-coach.log")

    flags = 0
    if sys.platform == "win32":
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "DETACHED_PROCESS", 0)

    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    with open(log_path, "ab") as log_f:
        subprocess.Popen(
            [py_exe, app_py],
            cwd=script_dir,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log_f,
            stderr=subprocess.STDOUT,
            creationflags=flags,
            close_fds=True,
        )

    deadline = time.monotonic() + 12.0
    while time.monotonic() < deadline:
        if is_up(timeout=0.5):
            if not no_open:
                webbrowser.open(URL)
            return 0
        time.sleep(0.2)

    tail = ""
    try:
        with open(log_path, "rb") as f:
            raw = f.read()[-4000:]
            tail = raw.decode("utf-8", errors="replace")[-800:].strip()
    except OSError:
        pass
    if not no_open:
        show_error(f"Chess Coach nu a putut porni pe {URL}.\n\n{tail or 'Vezi ' + log_path}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
