"""Sintesis de voz local con Kokoro. Se ejecuta con el Python de tools/tts/.venv (no con el del sistema).

Uso:
  python kokoro_synth.py list                 -> una voz por linea: nombre|idioma|genero
  python kokoro_synth.py synth manifiesto.json
El manifiesto es {"voice": "ef_dora", "speed": 1.0, "lang": "es", "outdir": "...", "items": [{"id": "...", "text": "..."}]}.
"""

from __future__ import annotations

import json
import sys
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODEL = HERE / "models" / "kokoro-v1.0.int8.onnx"
VOICES = HERE / "models" / "voices-v1.0.bin"


def list_voices() -> int:
    import numpy as np

    with np.load(VOICES) as z:
        names = sorted(z.files)
    for n in names:
        if n.startswith(("ef_", "em_")):
            print(f"{n}|es|{'Female' if n.startswith('ef_') else 'Male'}")
    return 0


def synth(manifest: str) -> int:
    import numpy as np
    from kokoro_onnx import Kokoro

    cfg = json.loads(Path(manifest).read_text(encoding="utf-8"))
    out = Path(cfg["outdir"])
    out.mkdir(parents=True, exist_ok=True)
    speed = min(2.0, max(0.5, float(cfg.get("speed", 1.0))))
    engine = Kokoro(str(MODEL), str(VOICES))
    for item in cfg["items"]:
        samples, rate = engine.create(item["text"], voice=cfg["voice"], speed=speed, lang=cfg.get("lang", "es"))
        pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
        with wave.open(str(out / f"{item['id']}.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(pcm.tobytes())
        print(f"ok|{item['id']}", flush=True)
    return 0


def main(argv: list[str]) -> int:
    if len(argv) >= 1 and argv[0] == "list":
        return list_voices()
    if len(argv) >= 2 and argv[0] == "synth":
        return synth(argv[1])
    print("uso: kokoro_synth.py list | synth manifiesto.json", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
