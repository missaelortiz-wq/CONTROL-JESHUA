import os
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
import webbrowser
from werkzeug.serving import make_server
from app import create_app


def buscar_puerto_libre() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def esperar_servidor(url: str, timeout: float = 10.0) -> None:
    inicio = time.monotonic()
    while time.monotonic() - inicio < timeout:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status < 500:
                    return
        except Exception:
            time.sleep(0.1)


def buscar_navegador_app() -> str | None:
    candidatos = [
        shutil.which("msedge"),
        os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
        os.path.join(os.environ.get("ProgramFiles", ""), "Microsoft", "Edge", "Application", "msedge.exe"),
        shutil.which("chrome"),
        os.path.join(os.environ.get("ProgramFiles", ""), "Google", "Chrome", "Application", "chrome.exe"),
        os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Google", "Chrome", "Application", "chrome.exe"),
    ]
    for ruta in candidatos:
        if ruta and os.path.isfile(ruta):
            return ruta
    return None


def main() -> None:
    app = create_app()
    puerto = buscar_puerto_libre()
    url = f"http://127.0.0.1:{puerto}"

    servidor = make_server("127.0.0.1", puerto, app, threaded=True)
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()

    esperar_servidor(f"{url}/login")

    navegador = buscar_navegador_app()
    if navegador:
        perfil = os.path.join(
            os.environ.get("LOCALAPPDATA") or app.instance_path,
            "ControlJeshua",
            "app_profile",
        )
        os.makedirs(perfil, exist_ok=True)
        proc = subprocess.Popen(
            [
                navegador,
                f"--app={url}",
                f"--user-data-dir={perfil}",
                "--no-first-run",
                "--no-default-browser-check",
            ]
        )
        try:
            proc.wait()
        finally:
            servidor.shutdown()
    else:
        webbrowser.open(url)
        try:
            while hilo.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            servidor.shutdown()


if __name__ == "__main__":
    main()
