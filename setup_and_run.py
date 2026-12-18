#!/usr/bin/env python3
"""Install MediOptima's locked dependencies, start both services, and smoke-check them."""

from __future__ import annotations

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
from typing import NoReturn

ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"
VENV = ROOT / ".venv"
API_HOST = "127.0.0.1"
API_PORT = int(os.environ.get("API_PORT", "8000"))
WEB_PORT = int(os.environ.get("WEB_PORT", "3000"))
API_URL = f"http://{API_HOST}:{API_PORT}"
WEB_URL = f"http://127.0.0.1:{WEB_PORT}"
MIN_PYTHON = (3, 11)
MIN_NODE = (20, 0)
processes: list[subprocess.Popen[bytes]] = []


def fail(message: str) -> NoReturn:
    print(f"\n[خطأ] {message}", file=sys.stderr)
    raise SystemExit(1)


def run(command: list[str], *, cwd: Path = ROOT) -> None:
    print("\n$ " + " ".join(command), flush=True)
    subprocess.run(command, cwd=cwd, check=True)


def python_version(executable: Path) -> tuple[int, int]:
    result = subprocess.run(
        [
            str(executable),
            "-c",
            "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')",
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    major, minor = result.stdout.strip().split(".")
    return int(major), int(minor)


def venv_python() -> Path:
    executable = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if executable.exists():
        try:
            if python_version(executable) >= MIN_PYTHON:
                return executable
        except (OSError, subprocess.CalledProcessError, ValueError):
            pass

    if sys.version_info[:2] < MIN_PYTHON:
        fail("يتطلب MediOptima إصدار Python 3.11 أو أحدث. ثبّت Python ثم أعد التشغيل.")

    print("إنشاء بيئة Python معزولة (.venv)…", flush=True)
    run([sys.executable, "-m", "venv", str(VENV)])
    if not executable.exists():
        fail("تعذر إنشاء بيئة Python. أعد تثبيت Python مع دعم venv.")
    return executable


def check_node() -> str:
    npm = shutil.which("npm")
    node = shutil.which("node")
    if not npm or not node:
        fail("يلزم تثبيت Node.js 20 أو أحدث (يتضمن npm) ثم إعادة تشغيل الملف.")
    result = subprocess.run(
        [node, "-p", "JSON.stringify(process.versions.node.split('.').map(Number))"],
        check=True,
        capture_output=True,
        text=True,
    )
    version = tuple(int(part) for part in json.loads(result.stdout))
    if version[:2] < MIN_NODE:
        fail(
            f"الإصدار الحالي من Node.js هو {'.'.join(map(str, version))}; المطلوب 20 أو أحدث."
        )
    print(f"Node.js {'.'.join(map(str, version))} جاهز.")
    return npm


def port_available(port: int) -> bool:
    with socket.socket() as sock:
        try:
            sock.bind((API_HOST, port))
        except OSError:
            return False
    return True


def npm_command(npm: str, arguments: list[str]) -> list[str]:
    if os.name == "nt":
        command = f'"{npm}" {" ".join(arguments)}'
        return [os.environ.get("COMSPEC", "cmd.exe"), "/d", "/c", command]
    return [npm, *arguments]


def install_dependencies(python: Path, npm: str) -> None:
    try:
        subprocess.run(
            [str(python), "-m", "pip", "--version"], check=True, capture_output=True
        )
    except subprocess.CalledProcessError:
        run([str(python), "-m", "ensurepip", "--upgrade"])
    run([str(python), "-m", "pip", "install", "-r", "requirements.txt"])
    npm_lock = FRONTEND / "package-lock.json"
    npm_manifest = FRONTEND / "package.json"
    install_marker = FRONTEND / "node_modules" / ".package-lock.json"
    manifests_changed = max(
        npm_lock.stat().st_mtime_ns, npm_manifest.stat().st_mtime_ns
    )
    if (
        not install_marker.is_file()
        or install_marker.stat().st_mtime_ns < manifests_changed
    ):
        run(npm_command(npm, ["ci"]), cwd=FRONTEND)
    else:
        print("اعتماديات الواجهة مثبتة ومتوافقة مع ملفات القفل.", flush=True)


def wait_for(
    url: str, process: subprocess.Popen[bytes], label: str, seconds: int = 150
) -> None:
    deadline = time.monotonic() + seconds
    last_error = "لم يرد الخادم بعد"
    while time.monotonic() < deadline:
        if process.poll() is not None:
            fail(f"توقف {label} أثناء بدء التشغيل (رمز الخروج {process.returncode}).")
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                if response.status == 200:
                    print(f"✓ {label} يعمل: {url}", flush=True)
                    return
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            last_error = str(error)
        time.sleep(1)
    fail(f"انتهت مهلة بدء {label}: {last_error}")


def stop_processes() -> None:
    for process in reversed(processes):
        if os.name == "nt":
            if process.poll() is not None:
                continue
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        else:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
    for process in reversed(processes):
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            if os.name == "nt":
                process.kill()
            else:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()


def open_browser(url: str) -> None:
    """Open the app unless the caller explicitly disabled browser launching."""
    if os.environ.get("BROWSER", "").strip().casefold() in {"none", "0", "false"}:
        print("فتح المتصفح متوقف حسب الإعداد.", flush=True)
        return
    webbrowser.open(url)


def main() -> None:
    os.chdir(ROOT)
    if (
        not (ROOT / "requirements.txt").is_file()
        or not (FRONTEND / "package-lock.json").is_file()
    ):
        fail("ملفات المتطلبات ناقصة. شغّل هذا الملف من مجلد MediOptima الكامل.")

    if not port_available(API_PORT) or not port_available(WEB_PORT):
        fail(
            f"المنفذ {API_PORT if not port_available(API_PORT) else WEB_PORT} مستخدم بالفعل. "
            "أوقف نسخة MediOptima المفتوحة أو غيّر API_PORT وWEB_PORT ثم أعد المحاولة."
        )

    python = venv_python()
    if python_version(python) < MIN_PYTHON:
        fail("يلزم Python 3.11 أو أحدث.")
    npm = check_node()
    install_dependencies(python, npm)

    env = os.environ.copy()
    env.setdefault("MEDIOPTIMA_DEMO_MODE", "1")
    env.setdefault("PRODUCTION", "0")
    env.setdefault("MEDIOPTIMA_API_ORIGIN", API_URL)

    api = subprocess.Popen(
        [
            str(python),
            "-m",
            "uvicorn",
            "server:app",
            "--host",
            API_HOST,
            "--port",
            str(API_PORT),
        ],
        cwd=ROOT,
        env=env,
        start_new_session=os.name != "nt",
    )
    processes.append(api)
    wait_for(f"{API_URL}/healthz", api, "واجهة البيانات")

    web = subprocess.Popen(
        npm_command(
            npm,
            ["run", "dev", "--", "--hostname", "127.0.0.1", "--port", str(WEB_PORT)],
        ),
        cwd=FRONTEND,
        env=env,
        start_new_session=os.name != "nt",
    )
    processes.append(web)
    wait_for(WEB_URL, web, "واجهة MediOptima")

    print("\nتم تشغيل MediOptima. أوقفه بالضغط على Ctrl+C.", flush=True)
    print(f"الواجهة: {WEB_URL}\nالخادم: {API_URL}/healthz", flush=True)
    open_browser(WEB_URL)
    while True:
        if api.poll() is not None:
            fail("توقف خادم البيانات.")
        if web.poll() is not None:
            fail("توقفت واجهة MediOptima.")
        time.sleep(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        if processes:
            print("\nإيقاف MediOptima…", flush=True)
        else:
            print("\nتم إلغاء الإعداد قبل تشغيل MediOptima.", flush=True)
            raise SystemExit(130)
    except subprocess.CalledProcessError as error:
        print(
            f"\nفشل تثبيت أحد المتطلبات أو تشغيله (رمز {error.returncode}).",
            file=sys.stderr,
        )
        raise SystemExit(error.returncode)
    finally:
        stop_processes()
