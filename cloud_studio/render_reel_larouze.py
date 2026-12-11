"""100% Original Larouze INFO Reels Safe-Area (1080x1920) Studio Renderer.

Layout:
- Top Broadcast Header: y = 0..110 (LAROUZE INFO + ANALIZ POLITIK + Gold Progress Bar)
- Upper Motion Graphics Stage: y = 110..650 (100% ABOVE Reels/TikTok caption & UI zone!)
- Lower Speaker/Presenter Stage: y = 650..1920 (Face centered cleanly; Reels caption falls on dark desk)
- Audio: Gemini TTS 'Zephyr' Creole Voiceover + Studio Suspense Bed (Crypto, EQ-carved at 2.2kHz)
"""

import argparse
import math
import os
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageChops

from tts_zephyr import FFMPEG, generate_voice_zephyr, probe_duration

ROOT = Path(__file__).resolve().parent.parent
HOST_DEFAULT = ROOT / "assets" / "larouze_host_loop.mp4"
SUSPENSE_DEFAULT = ROOT / "assets" / "crypto_suspense.mp3"

W, HH, PH = 1080, 110, 540
VID_Y = HH + PH
VID_H = 1920 - VID_Y
NAVY = (9, 17, 40)
NAVY2 = (14, 26, 58)
RED = (215, 38, 61)
GOLD = (251, 191, 36)
WHITE = (255, 255, 255)
GREY = (148, 163, 184)


def load_font(size: int, bold: bool = True):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/ariblk.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def ease(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def fit_font(draw, text: str, max_w: int, start: int = 40, min_sz: int = 24):
    sz = start
    while sz > min_sz:
        f = load_font(sz, True)
        if draw.textlength(text, font=f) <= max_w:
            return f
        sz -= 2
    return load_font(min_sz, True)


def build_top_frame(t: float, dur: float, kicker: str, headline: str, summary: str, photo: Image.Image | None) -> Image.Image:
    im = Image.new("RGBA", (W, HH + PH), NAVY + (255,))
    d = ImageDraw.Draw(im)

    # Header (0..110)
    for y in range(HH):
        k = y / HH
        c = tuple(int(NAVY2[i] * k + NAVY[i] * (1 - k)) for i in range(3))
        d.line([(0, y), (W, y)], fill=c + (255,))
    d.rounded_rectangle((36, 22, 390, 88), radius=10, fill=RED + (255,))
    f_br = load_font(34, True)
    d.text((54, 55), "LAROUZE", font=f_br, fill=WHITE + (255,), anchor="lm")
    d.text((54 + int(d.textlength("LAROUZE ", font=f_br)), 55), "INFO", font=f_br, fill=NAVY + (255,), anchor="lm")

    pulse = 0.5 + 0.5 * math.sin(t * 5.0)
    d.rounded_rectangle((750, 28, 1044, 82), radius=26, fill=(255, 255, 255, 16), outline=(255, 255, 255, 70), width=2)
    d.ellipse([774, 46, 792, 64], fill=(RED[0], RED[1], RED[2], int(120 + 135 * pulse)))
    d.text((806, 55), "ANALIZ POLITIK", font=load_font(22, True), fill=WHITE + (255,), anchor="lm")
    d.rectangle([0, HH - 6, W, HH], fill=(255, 255, 255, 28))
    d.rectangle([0, HH - 6, int(W * min(1.0, t / max(0.1, dur))), HH], fill=GOLD + (255,))

    # Upper Motion Graphics Stage (110..650)
    for x in range(0, W, 60):
        d.line([(x, HH), (x, HH + PH)], fill=(255, 255, 255, 7))
    for y in range(HH, HH + PH, 60):
        d.line([(0, y), (W, y)], fill=(255, 255, 255, 7))
    d.rectangle([0, HH + PH - 6, W, HH + PH], fill=RED + (255,))

    a = ease(t / 0.45)
    kf = load_font(21, True)
    kw = int(d.textlength(kicker.upper(), font=kf)) + 34
    d.rounded_rectangle((40, HH + 24, 40 + kw, HH + 62), radius=6, fill=RED + (int(255 * a),))
    d.text((57, HH + 43), kicker.upper(), font=kf, fill=WHITE + (int(255 * a),), anchor="lm")

    hf = fit_font(d, headline.upper(), 1000, 42, 26)
    d.text((40, HH + 74), headline.upper(), font=hf, fill=WHITE + (int(255 * a),))
    ul = int(min(d.textlength(headline.upper(), font=hf), 940) * ease((t - 0.25) / 0.6))
    d.rectangle([40, HH + 130, 40 + ul, HH + 134], fill=GOLD + (255,))

    # Left Editorial Summary Card + Right Ken Burns Verified News Photo
    d.rounded_rectangle((40, HH + 158, 500, HH + 504), radius=14, fill=(255, 255, 255, 16), outline=(255, 255, 255, 55), width=2)
    sf = load_font(26, False)
    words, lines, cur = summary.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if d.textlength(test, font=sf) <= 420:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    for idx, ln in enumerate(lines[:8]):
        d.text((60, HH + 180 + idx * 38), ln, font=sf, fill=WHITE + (245,))

    if photo is not None:
        pw, ph = 520, 346
        zoom = 1.0 + 0.08 * min(1.0, t / max(1.0, dur))
        iw, ih = photo.size
        s = max(pw / iw, ph / ih) * zoom
        rw, rh = int(iw * s), int(ih * s)
        res = photo.resize((rw, rh), Image.Resampling.LANCZOS)
        x0, y0 = (rw - pw) // 2, (rh - ph) // 3
        crop = res.crop((x0, y0, x0 + pw, y0 + ph)).convert("RGBA")
        mask = Image.new("L", (pw, ph), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, pw - 1, ph - 1), radius=14, fill=255)
        crop.putalpha(mask)
        im.alpha_composite(crop, (520, HH + 158))
        d.rounded_rectangle((520, HH + 158, 1040, HH + 504), radius=14, outline=(255, 255, 255, 95), width=2)

    return im


def render_reel(photo_path: str, kicker: str, headline: str, summary: str, spoken_script: str, out_mp4: str, host_mp4: str | None = None):
    vo_wav = str(Path(out_mp4).with_suffix(".vo.wav"))
    dur = max(12.0, min(60.0, generate_voice_zephyr(spoken_script, vo_wav) + 1.0))
    fps = 24
    nf = int(dur * fps) + 1
    photo = Image.open(photo_path).convert("RGB") if photo_path and os.path.exists(photo_path) else None
    host_src = host_mp4 if (host_mp4 and os.path.exists(host_mp4)) else str(HOST_DEFAULT)
    has_susp = SUSPENSE_DEFAULT.exists()

    if has_susp:
        fc = (
            f"color=c=0x091128:s=1080x1920:r={fps}:d={dur:.2f}[bg];"
            f"[0:v]scale=1080:{VID_H}:force_original_aspect_ratio=increase,crop=1080:{VID_H}[v];"
            f"[bg][v]overlay=0:{VID_Y}:shortest=1[a];"
            f"[a][1:v]overlay=0:0[vo];"
            f"[2:a]volume=1.15[voice];"
            f"[3:a]equalizer=f=2200:t=q:w=1.2:g=-4,afade=t=in:st=0:d=0.6,afade=t=out:st={max(1.0, dur-2.0):.2f}:d=2.0,volume=0.20[m];"
            f"[voice][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[ao]"
        )
        cmd = [
            FFMPEG, "-y", "-v", "error",
            "-stream_loop", "-1", "-t", f"{dur:.2f}", "-i", host_src,
            "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{HH + PH}", "-r", str(fps), "-i", "-",
            "-i", vo_wav,
            "-ss", "4", "-stream_loop", "-1", "-t", f"{dur:.2f}", "-i", str(SUSPENSE_DEFAULT),
            "-filter_complex", fc, "-map", "[vo]", "-map", "[ao]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(fps),
            "-c:a", "aac", "-b:a", "192k", "-t", f"{dur:.2f}", "-movflags", "+faststart", out_mp4,
        ]
    else:
        fc = (
            f"color=c=0x091128:s=1080x1920:r={fps}:d={dur:.2f}[bg];"
            f"[0:v]scale=1080:{VID_H}:force_original_aspect_ratio=increase,crop=1080:{VID_H}[v];"
            f"[bg][v]overlay=0:{VID_Y}:shortest=1[a];"
            f"[a][1:v]overlay=0:0[vo]"
        )
        cmd = [
            FFMPEG, "-y", "-v", "error",
            "-stream_loop", "-1", "-t", f"{dur:.2f}", "-i", host_src,
            "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{HH + PH}", "-r", str(fps), "-i", "-",
            "-i", vo_wav,
            "-filter_complex", fc, "-map", "[vo]", "-map", "2:a",
            "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(fps),
            "-c:a", "aac", "-b:a", "192k", "-t", f"{dur:.2f}", "-movflags", "+faststart", out_mp4,
        ]

    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(nf):
        frame = build_top_frame(i / fps, dur, kicker, headline, summary, photo)
        p.stdin.write(frame.tobytes())
    p.stdin.close()
    p.wait()
    if os.path.exists(vo_wav):
        os.remove(vo_wav)
    print(f"Rendered Larouze Reels Safe-Area video ({dur:.1f}s) -> {out_mp4}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--photo", required=True)
    ap.add_argument("--kicker", required=True)
    ap.add_argument("--headline", required=True)
    ap.add_argument("--summary", required=True)
    ap.add_argument("--script", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--host", default=None)
    args = ap.parse_args()
    render_reel(args.photo, args.kicker, args.headline, args.summary, args.script, args.out, args.host)
