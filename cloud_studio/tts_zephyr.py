"""Reusable Gemini TTS ('Zephyr' — natural Haitian Creole news anchor) + Edge-TTS fallback for Larouze INFO Cloud."""

import asyncio
import base64
import json
import os
import shutil
import subprocess
import urllib.request
from pathlib import Path


def _ffmpeg_bin(name: str = "ffmpeg") -> str:
    found = shutil.which(name)
    if found:
        return found
    winget = Path.home() / "AppData/Local/Microsoft/WinGet/Packages"
    if winget.exists():
        for exe in winget.rglob(f"{name}.exe"):
            return str(exe)
    return name


FFMPEG = _ffmpeg_bin("ffmpeg")
FFPROBE = _ffmpeg_bin("ffprobe")


def probe_duration(file_path: str) -> float:
    out = subprocess.check_output(
        [
            FFPROBE, "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(file_path),
        ],
        text=True,
    ).strip()
    return float(out)


def generate_voice_zephyr(text: str, out_wav: str, api_key: str | None = None) -> float:
    """Synthesize Haitian Creole news narration using Gemini TTS voice 'Zephyr' (with Edge-TTS fallback)."""
    # Ensure multilingual/French TTS pronounces the final 'e' in Larouze (Creole 'e' = 'é') instead of silent 'Larouz'
    import re as _re
    text = _re.sub(r"\b[Ll]arouze\b", "Larouzé", text)
    key = (api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
    out_path = Path(out_wav)
    if out_path.exists() and out_path.stat().st_size > 4000:
        return probe_duration(str(out_path))

    if key:
        for model in ["gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts", "gemini-3.1-flash-tts-preview"]:
            try:
                resp_fmt = {"type": "audio"} if "3.1" in model else {"type": "audio", "mime_type": "audio/wav", "sample_rate": 24000}
                payload = json.dumps({
                    "model": model,
                    "input": [{
                        "type": "user_input",
                        "content": [{
                            "type": "text",
                            "text": text,
                            "annotations": [{
                                "type": "speech_metadata",
                                "style": "présentatrice de journal télévisé en créole haïtien, voix claire, posée et professionnelle, vitesse 1.0x",
                            }],
                        }],
                    }],
                    "response_format": resp_fmt,
                    "generation_config": {"speech_config": [{"voice": "Zephyr"}]},
                }).encode("utf-8")
                req = urllib.request.Request(
                    "https://generativelanguage.googleapis.com/v1beta/interactions",
                    data=payload,
                    headers={"Content-Type": "application/json", "x-goog-api-key": key},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=60) as r:
                    data = json.loads(r.read().decode("utf-8"))
                blocks = [c for st in data.get("steps", []) for c in st.get("content", [])] + data.get("outputs", [])
                audio_blk = next(
                    (b for b in blocks if b.get("type") == "audio" or str(b.get("mime_type", "")).startswith("audio")),
                    None,
                )
                b64 = (audio_blk or {}).get("data") or (audio_blk or {}).get("audio", {}).get("data") or data.get("output_audio", {}).get("data")
                if b64:
                    out_path.write_bytes(base64.b64decode(b64))
                    return probe_duration(str(out_path))
            except Exception as exc:
                print(f"[Zephyr TTS warning] {model}: {exc}")

    # Graceful fallback: Microsoft Edge-TTS French female anchor (free, zero API key needed)
    import edge_tts
    tmp_mp3 = str(out_path.with_suffix(".mp3"))
    async def _run():
        await edge_tts.Communicate(text, "fr-FR-DeniseNeural", rate="+4%").save(tmp_mp3)
    asyncio.run(_run())
    subprocess.run([FFMPEG, "-y", "-v", "error", "-i", tmp_mp3, "-ar", "24000", "-ac", "1", str(out_path)], check=True)
    if os.path.exists(tmp_mp3):
        os.remove(tmp_mp3)
    return probe_duration(str(out_path))
