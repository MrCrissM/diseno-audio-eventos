"""Narracion local con las voces de Windows: frases -> WAV -> pista de audio -> MP4 con sonido. Sin nube ni cuentas."""

from __future__ import annotations

import array
import json
import math
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from typing import Any, Callable

SCRIPT = Path(__file__).resolve().parent / "assets" / "tts_onecore.ps1"
TTS_DIR = Path(__file__).resolve().parents[2] / "tools" / "tts"
KOKORO_SCRIPT = TTS_DIR / "kokoro_synth.py"
KOKORO_MODELS = (TTS_DIR / "models" / "kokoro-v1.0.int8.onnx", TTS_DIR / "models" / "voices-v1.0.bin")

ENGINES = ("kokoro", "windows")
VOICE_PREFERENCE = {"kokoro": ("ef_dora", "em_alex", "em_santa"), "windows": ("Laura", "Helena", "Pablo")}
DEFAULT_RATE = {"kokoro": 1.0, "windows": 1.15}

LETTERS = {"A": "a", "B": "be", "C": "ce", "D": "de", "E": "e", "F": "efe", "G": "ge", "H": "hache", "I": "i", "J": "jota", "K": "ka",
           "L": "ele", "M": "eme", "N": "ene", "O": "o", "P": "pe", "Q": "cu", "R": "erre", "S": "ese", "T": "te", "U": "u", "V": "uve",
           "W": "uve doble", "X": "equis", "Y": "ye", "Z": "zeta"}
WORDS = {"THRU": "tru", "CH": "canales", "EON": "eon"}


class NarrationError(Exception):
    pass


def powershell() -> str | None:
    """Solo Windows PowerShell: PowerShell 7 no incluye la proyeccion WinRT que usan las voces."""
    return shutil.which("powershell") if sys.platform == "win32" else None


def kokoro_python() -> Path:
    return TTS_DIR / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")


def kokoro_available() -> bool:
    """Voz neuronal local lista: entorno de tools/tts y modelo descargados (python tools/tts/instalar.py)."""
    return kokoro_python().exists() and KOKORO_SCRIPT.exists() and all(m.exists() for m in KOKORO_MODELS)


def default_rate(engine: str | None) -> float:
    return DEFAULT_RATE.get(engine or "windows", 1.0)


def _run(args: list[str], timeout: int = 300) -> subprocess.CompletedProcess[str]:
    ps = powershell()
    if not ps:
        raise NarrationError("Las voces de Windows necesitan Windows con Windows PowerShell.")
    return subprocess.run([ps, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT), *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def _run_kokoro(args: list[str], timeout: int = 900) -> subprocess.CompletedProcess[str]:
    if not kokoro_available():
        raise NarrationError("La voz neuronal local no esta instalada. Ejecuta:  python tools/tts/instalar.py")
    env = {**__import__("os").environ, "PYTHONIOENCODING": "utf-8"}
    return subprocess.run([str(kokoro_python()), str(KOKORO_SCRIPT), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout, env=env)


def _parse(stdout: str, engine: str) -> list[dict[str, str]]:
    voices = []
    for line in stdout.splitlines():
        parts = line.strip().split("|")
        if len(parts) == 3:
            voices.append({"name": parts[0], "lang": parts[1], "gender": parts[2], "engine": engine})
    return voices


def list_voices(engine: str | None = None) -> list[dict[str, str]]:
    """Voces instaladas de los motores disponibles (o de uno solo). Cada voz lleva su 'engine'."""
    voices: list[dict[str, str]] = []
    problems: list[str] = []
    if engine in (None, "kokoro") and kokoro_available():
        res = _run_kokoro(["list"], 120)
        if res.returncode == 0:
            voices += _parse(res.stdout, "kokoro")
        else:
            problems.append(f"kokoro: {(res.stderr or res.stdout).strip()[:150]}")
    if engine in (None, "windows") and powershell():
        res = _run(["-Mode", "list"], 60)
        if res.returncode == 0:
            voices += _parse(res.stdout, "windows")
        else:
            problems.append(f"windows: {(res.stderr or res.stdout).strip()[:150]}")
    if not voices:
        raise NarrationError("No se encontraron voces. " + ("; ".join(problems) or
                             "Instala la voz neuronal con  python tools/tts/instalar.py  o usa Windows con voces en espanol."))
    return voices


def pick_voice(voices: list[dict[str, str]], wanted: str | None = None, engine: str | None = None) -> dict[str, str]:
    pool = [v for v in voices if not engine or v.get("engine", "windows") == engine]
    if wanted:
        hit = next((v for v in pool if wanted.lower() == v["name"].lower()), None) or next((v for v in pool if wanted.lower() in v["name"].lower()), None)
        if not hit:
            raise NarrationError(f"No hay ninguna voz que coincida con '{wanted}'. Disponibles: {', '.join(v['name'] for v in pool) or 'ninguna'}")
        return hit
    spanish = [v for v in pool if v["lang"].lower().startswith("es")]
    if not spanish:
        raise NarrationError("No hay voces en espanol instaladas (Configuracion > Hora e idioma > Voz).")
    for eng in ENGINES:
        for pref in VOICE_PREFERENCE[eng]:
            for v in spanish:
                if v.get("engine", "windows") == eng and pref.lower() in v["name"].lower():
                    return v
    return spanish[0]


def wav_seconds(path: str | Path) -> float:
    with wave.open(str(path)) as w:
        return w.getnframes() / w.getframerate()


def synthesize(items: list[tuple[str, str]], voice: dict[str, str], outdir: str | Path, rate: float = 1.0,
               log: Callable[[str], None] = print) -> dict[str, Path]:
    """items = [(id, texto)]. Reutiliza los WAV que ya existan en outdir (el id es un hash del texto, la voz y el ritmo)."""
    out = Path(outdir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    todo = [(i, t) for i, t in items if not (out / f"{i}.wav").exists()]
    if todo:
        manifest = out / "manifiesto.json"
        engine = voice.get("engine", "windows")
        log(f"Sintetizando {len(todo)} frases (voz {voice['name']}, motor {engine})...")
        try:
            if engine == "kokoro":
                manifest.write_text(json.dumps({"voice": voice["name"], "speed": rate, "lang": "es", "outdir": str(out),
                                                "items": [{"id": i, "text": t} for i, t in todo]}, ensure_ascii=False), encoding="utf-8")
                res = _run_kokoro(["synth", str(manifest)])
            else:
                manifest.write_text(json.dumps([{"id": i, "text": t} for i, t in todo], ensure_ascii=False), encoding="utf-8")
                res = _run(["-Mode", "synth", "-Voice", voice["name"].replace("Microsoft ", ""), "-Manifest", str(manifest), "-OutDir", str(out), "-Rate", str(rate)])
        finally:
            manifest.unlink(missing_ok=True)
        if res.returncode != 0:
            raise NarrationError(f"La sintesis de voz fallo: {(res.stderr or res.stdout).strip()[-300:]}")
    paths = {}
    for i, _ in items:
        f = out / f"{i}.wav"
        if not f.exists() or f.stat().st_size < 1000:
            raise NarrationError(f"No se genero el audio de la frase {i}.")
        paths[i] = f
    return paths


def _letters(token: str) -> str:
    return " ".join(LETTERS.get(c, c) for c in token)


def speakable(text: str) -> str:
    """Convierte texto de pantalla en texto para pronunciar: unidades, parentesis y siglas."""
    t = " ".join(str(text).split())
    t = re.sub(r"(\d+(?:[.,]\d+)?)\s*x\s*(\d+(?:[.,]\d+)?)\s*m\b", r"\1 por \2 metros", t)
    t = re.sub(r"\b1\s*m\b", "1 metro", t)
    t = re.sub(r"(\d+(?:[.,]\d+)?)\s*m\b", r"\1 metros", t)
    t = re.sub(r"(\d+(?:[.,]\d+)?)\s*W\b", r"\1 vatios", t)
    t = re.sub(r"(\d+(?:[.,]\d+)?)\s*dB\b", r"\1 decibelios", t)
    t = re.sub(r"(\d+(?:[.,]\d+)?)\s*kg\b", r"\1 kilos", t)
    t = re.sub(r"(\d+(?:[.,]\d+)?)\s*ms\b", r"\1 milisegundos", t)
    t = re.sub(r"(\d+(?:[.,]\d+)?)\s*ohm\b", r"\1 ohmios", t)
    t = re.sub(r"\b([A-Z]{1,3})(\d+)([A-Z]{1,2})\b", lambda m: f"{_letters(m.group(1))} {m.group(2)} {_letters(m.group(3))}", t)
    t = re.sub(r"\s*\(([^)]*)\)", r", \1,", t)

    def token(m: re.Match[str]) -> str:
        word, digits = m.group(1), m.group(2)
        if word in WORDS:
            return (WORDS[word] + (f" {digits}" if digits else "")).strip()
        if len(word) == 1 and not digits:
            return m.group(0)
        return (_letters(word) + (f" {digits}" if digits else "")).strip()

    t = re.sub(r"\b([A-Z]{1,5})(\d*)\b", token, t)
    t = re.sub(r"\s+,", ",", t)
    t = re.sub(r",\s*,+", ",", t)
    t = re.sub(r",\s*([.;:!?])", r"\1", t)
    t = re.sub(r"^[,;\s]+|[,;]+\s*$", "", t)
    return re.sub(r"\s+", " ", t).strip()


def plan_timing(scenes: list[dict[str, Any]], durations: dict[str, list[float]], pad: float = 1.2, gap: float = 0.4,
                kmax: float = 1.8, lead: float = 0.3) -> dict[str, dict[str, Any]]:
    """Reparte la locucion de cada escena en secuencia, sin solaparse.

    La animacion se estira por k (hasta kmax) para que los subtitulos sigan a lo que se dibuja; si aun asi la voz
    necesita mas tiempo, la escena se alarga y la animacion queda en su estado final.
    """
    out: dict[str, dict[str, Any]] = {}
    for s in scenes:
        caps, ds, base = s["captions"], durations.get(s["id"]), s["bdur"]
        if not caps or not ds:
            out[s["id"]] = {"k": 1.0, "dur": base, "starts": [c[0] for c in caps]}
            continue

        def layout(k: float) -> tuple[list[float], float]:
            starts: list[float] = []
            end = 0.0
            for c, d in zip(caps, ds):
                st = max(c[0] * k, lead, end + (gap if starts else 0.0))
                starts.append(st)
                end = st + d
            return starts, end

        k = 1.0
        for _ in range(12):
            _, end = layout(k)
            nk = min(kmax, max(1.0, max(base * k, end + pad) / base))
            if abs(nk - k) < 1e-4:
                break
            k = nk
        starts, end = layout(k)
        out[s["id"]] = {"k": k, "dur": max(base * k, end + pad), "starts": starts}
    return out


def _read(path: str | Path) -> tuple[array.array, int]:
    with wave.open(str(path)) as w:
        if w.getsampwidth() != 2 or w.getnchannels() != 1:
            raise NarrationError(f"Formato de audio no soportado en {Path(path).name} (se espera mono de 16 bits).")
        data = array.array("h")
        data.frombytes(w.readframes(w.getnframes()))
        rate = w.getframerate()
    if sys.byteorder == "big":
        data.byteswap()
    return data, rate


def trim(data: array.array, rate: int, threshold: float = 0.02, lead: float = 0.05, tail: float = 0.15) -> array.array:
    """Quita el silencio del inicio y del final (las voces dejan casi 1 s) conservando un pequeno margen natural."""
    if not len(data):
        return data
    peak = max(map(abs, data)) or 1
    thr = max(30, int(peak * threshold))
    first = next((i for i, x in enumerate(data) if abs(x) > thr), 0)
    last = len(data) - 1 - next((i for i, x in enumerate(reversed(data)) if abs(x) > thr), 0)
    return data[max(0, first - int(lead * rate)): min(len(data), last + 1 + int(tail * rate))]


def clip_seconds(path: str | Path) -> float:
    """Duracion de la frase sin el silencio sobrante: es la que se usa para repartir el tiempo."""
    data, rate = _read(path)
    return len(trim(data, rate)) / rate


def build_track(placements: list[tuple[Path, float]], total: float, out_wav: str | Path, peak: float = 0.85, fade_ms: float = 10.0) -> Path:
    """Mezcla los clips (recortados y con el mismo nivel de pico) en una pista mono de 16 bits con la duracion exacta del video."""
    if not placements:
        raise NarrationError("No hay frases que mezclar.")
    rate = None
    clips: list[tuple[array.array, int]] = []
    for path, start in placements:
        data, r = _read(path)
        rate = rate or r
        if r != rate:
            raise NarrationError("Los clips tienen distinta frecuencia de muestreo.")
        clips.append((trim(data, r), int(round(start * r))))
    assert rate
    fade = max(1, int(rate * fade_ms / 1000))
    track = array.array("h", bytes(2 * int(math.ceil(total * rate))))
    for data, at in clips:
        n = len(data)
        if not n:
            continue
        gain = min(4.0, peak * 32767 / (max(map(abs, data)) or 1))
        for i in range(n):
            j = at + i
            if j >= len(track):
                break
            g = i / fade if i < fade else ((n - 1 - i) / fade if i >= n - fade else 1.0)
            track[j] = max(-32768, min(32767, track[j] + int(data[i] * gain * g)))
    if sys.byteorder == "big":
        track.byteswap()
    out = Path(out_wav)
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(track.tobytes())
    return out


def mux(ffmpeg: str, video: str | Path, wav: str | Path, out: str | Path) -> Path:
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(video), "-i", str(wav), "-map", "0:v:0", "-map", "1:a:0",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(out)]
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    if res.returncode != 0:
        raise NarrationError(f"ffmpeg no pudo unir el audio: {res.stderr.strip()[:300]}")
    return Path(out)


def fmt(t: float) -> str:
    return f"{int(t // 60)}:{int(t % 60):02d}"
