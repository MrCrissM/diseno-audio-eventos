"""Instala la voz neuronal local (Kokoro) en tools/tts: entorno aislado, paquete y modelo.

    python tools/tts/instalar.py

Descarga solo desde PyPI y GitHub (el proxy corporativo bloquea Hugging Face, donde estan los modelos de Piper).
No toca el Python del sistema. Es idempotente: lo que ya esta no se vuelve a bajar.
"""

from __future__ import annotations

import json
import ssl
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
VENV = HERE / ".venv"
MODELS = HERE / "models"
TAG = "model-files-v1.0"
ASSETS = ("kokoro-v1.0.int8.onnx", "voices-v1.0.bin")
PACKAGES = ("kokoro-onnx", "soundfile")


def _get(url: str, timeout: int = 60):
    ctx = ssl.create_default_context()
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=timeout, context=ctx)


def venv_python() -> Path:
    return VENV / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def main() -> int:
    if not venv_python().exists():
        print("Creando entorno aislado en tools/tts/.venv ...")
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
    print("Instalando", ", ".join(PACKAGES), "...")
    subprocess.run([str(venv_python()), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", *PACKAGES], check=True)

    MODELS.mkdir(exist_ok=True)
    rel = json.loads(_get(f"https://api.github.com/repos/thewh1teagle/kokoro-onnx/releases/tags/{TAG}").read())
    sizes = {a["name"]: (a["size"], a["browser_download_url"]) for a in rel["assets"]}
    for name in ASSETS:
        size, url = sizes[name]
        dest = MODELS / name
        if dest.exists() and dest.stat().st_size == size:
            print("ya existe", name)
            continue
        print(f"Descargando {name} ({size / 1e6:.0f} MB) ...")
        with _get(url, 900) as r, open(dest, "wb") as f:
            while chunk := r.read(1 << 20):
                f.write(chunk)
        if dest.stat().st_size != size:
            dest.unlink()
            print(f"ERROR: tamano incorrecto en {name}", file=sys.stderr)
            return 1
    probe = subprocess.run([str(venv_python()), str(HERE / "kokoro_synth.py"), "list"], capture_output=True, text=True)
    print("Voces en espanol:", ", ".join(l.split("|")[0] for l in probe.stdout.splitlines()) or "ninguna")
    return 0 if probe.returncode == 0 and probe.stdout.strip() else 1


if __name__ == "__main__":
    raise SystemExit(main())
