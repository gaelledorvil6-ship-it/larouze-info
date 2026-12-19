"""Larouze INFO Editorial News Reel Renderer (Cream / Navy / Gold 4-Step Timeline Format).

Matches the exact Larouze INFO Facebook Reels visual identity:
- Warm cream/beige gradient canvas (1080x1920) with thin navy top/bottom edge bars
- Top-left circular LAROUZE INFO logo + divider + dark navy category pill
- Bold 2-line condensed navy headline with the key location/word highlighted in yellow/gold
- Central rounded media frame (y=415..1065) with Ken Burns motion + in-frame LAROUZE INFO location badge
- Dynamic 4-phase lower-third + 4-node horizontal progress timeline (y=1100..1460, above Reels caption)
- Bottom @LarouzeInfo gold pill
- Audio: Gemini TTS 'Zephyr' (with 'Larouzé' pronunciation fix) + studio suspense bed
"""

import argparse
import os
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

from tts_zephyr import FFMPEG, generate_voice_zephyr

ROOT = Path(__file__).resolve().parent.parent
LOGO_DEFAULT = ROOT / "assets" / "larouze_logo.jpg"
SUSPENSE_DEFAULT = ROOT / "assets" / "crypto_suspense.mp3"

W, H = 1080, 1920
CREAM_TOP = (244, 239, 230)
CREAM_BOT = (230, 222, 200)
NAVY = (15, 43, 91)
GOLD = (242, 194, 0)
WHITE = (255, 255, 255)
GRAY_NODE = (176, 174, 166)
DARK_TEXT = (25, 35, 55)


def load_font(size: int, bold: bool = True):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/ariblk.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def fit_font(draw, text: str, max_w: int, start: int = 58, min_sz: int = 30, bold: bool = True):
    sz = start
    while sz > min_sz:
        f = load_font(sz, bold)
        if draw.textlength(text, font=f) <= max_w:
            return f
        sz -= 2
    return load_font(min_sz, bold)


def make_static_base(badge: str, title1: str, title2: str, highlight_word: str, loc_tag: str) -> Image.Image:
    im = Image.new("RGBA", (W, H), CREAM_TOP + (255,))
    d = ImageDraw.Draw(im)

    # Cream gradient
    for y in range(H):
        k = y / H
        c = tuple(int(CREAM_TOP[i] * (1 - k) + CREAM_BOT[i] * k) for i in range(3))
        d.line([(0, y), (W, y)], fill=c + (255,))

    # Top & bottom thin navy strips
    d.rectangle([0, 0, W, 14], fill=NAVY + (255,))
    d.rectangle([0, H - 14, W, H], fill=NAVY + (255,))

    # Top-left circular brand emblem + header
    if LOGO_DEFAULT.exists():
        lg = Image.open(LOGO_DEFAULT).convert("RGBA").resize((84, 84), Image.Resampling.LANCZOS)
        mk = Image.new("L", (84, 84), 0)
        ImageDraw.Draw(mk).ellipse((0, 0, 83, 83), fill=255)
        d.ellipse((44, 38, 134, 128), fill=NAVY + (255,), outline=GOLD + (255,), width=3)
        im.paste(lg, (47, 41), mk)

    d.text((152, 62), "LAROUZE INFO", font=load_font(30, True), fill=NAVY + (255,))
    d.text((152, 100), "AKTYALITE & ENSPIRASYON", font=load_font(17, True), fill=(110, 118, 132, 255))
    d.line([(48, 144), (1032, 144)], fill=NAVY + (140,), width=2)

    # Category pill
    bf = load_font(22, True)
    btxt = badge.upper()
    bw = int(d.textlength(btxt, font=bf)) + 44
    d.rounded_rectangle((48, 166, 48 + bw, 214), radius=10, fill=NAVY + (255,))
    d.text((48 + bw // 2, 190), btxt, font=bf, fill=WHITE + (255,), anchor="mm")

    # 2-Line Headline with Gold Highlight Box on the key word
    t1 = title1.upper()
    t2 = title2.upper()
    f1 = fit_font(d, t1, 980, 56, 34, True)
    d.text((48, 240), t1, font=f1, fill=NAVY + (255,))

    f2 = fit_font(d, t2, 950, 56, 32, True)
    hw = highlight_word.upper().strip()
    if hw and hw in t2:
        idx = t2.index(hw)
        pre = t2[:idx]
        post = t2[idx + len(hw):]
        x = 48
        if pre:
            d.text((x, 314), pre, font=f2, fill=NAVY + (255,))
            x += int(d.textlength(pre, font=f2))
        hw_w = int(d.textlength(hw, font=f2)) + 20
        d.rounded_rectangle((x - 4, 308, x + hw_w - 4, 378), radius=8, fill=GOLD + (255,))
        d.text((x + 6, 314), hw, font=f2, fill=NAVY + (255,))
        if post:
            d.text((x + hw_w + 2, 314), post, font=f2, fill=NAVY + (255,))
    else:
        d.text((48, 314), t2, font=f2, fill=NAVY + (255,))

    # Bottom branding pill
    f_bot = load_font(22, True)
    d.text((395, 1848), "LAROUZE INFO  •", font=f_bot, fill=NAVY + (255,), anchor="rm")
    d.rounded_rectangle((412, 1824, 650, 1872), radius=12, fill=GOLD + (255,))
    d.text((531, 1848), "@LarouzeInfo", font=f_bot, fill=NAVY + (255,), anchor="mm")

    return im


def draw_frame(t: float, dur: float, base: Image.Image, photo: Image.Image | None, loc_tag: str, phases: list[tuple[str, str, str]]) -> Image.Image:
    im = base.copy()
    d = ImageDraw.Draw(im)

    # Central rounded media box (60..1020, 410..1055)
    mx, my, mw, mh = 60, 410, 960, 645
    d.rounded_rectangle((mx + 4, my + 8, mx + mw + 4, my + mh + 8), radius=24, fill=(0, 0, 0, 45))

    if photo is not None:
        zoom = 1.0 + 0.08 * min(1.0, t / max(1.0, dur))
        iw, ih = photo.size
        s = max(mw / iw, mh / ih) * zoom
        rw, rh = int(iw * s), int(ih * s)
        res = photo.resize((rw, rh), Image.Resampling.LANCZOS)
        x0, y0 = (rw - mw) // 2, (rh - mh) // 3
        crop = res.crop((x0, y0, x0 + mw, y0 + mh)).convert("RGBA")
        mask = Image.new("L", (mw, mh), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, mw - 1, mh - 1), radius=24, fill=255)
        im.paste(crop, (mx, my), mask)
    d.rounded_rectangle((mx, my, mx + mw, my + mh), radius=24, outline=NAVY + (220,), width=4)

    # In-video corner badge (top-left of media frame)
    d.rounded_rectangle((mx + 22, my + 22, mx + 332, my + 104), radius=12, fill=NAVY + (235,), outline=GOLD + (255,), width=3)
    d.text((mx + 40, my + 48), "LAROUZE INFO", font=load_font(24, True), fill=WHITE + (255,), anchor="lm")
    d.text((mx + 40, my + 82), loc_tag.upper()[:24], font=load_font(17, True), fill=GOLD + (255,), anchor="lm")

    # Determine active phase (0..3)
    step = min(3, int((t / max(0.1, dur)) * 4))
    p_title, p_sub, _ = phases[step]

    # Phase title + yellow bullet + 1-line Creole summary (y=1100..1245)
    pf = fit_font(d, p_title.upper(), 960, 44, 28, True)
    d.text((540, 1135), p_title.upper(), font=pf, fill=NAVY + (255,), anchor="mm")

    sf = fit_font(d, p_sub, 900, 26, 18, True)
    sw = int(d.textlength(p_sub, font=sf))
    sx = 540 - sw // 2
    d.ellipse((sx - 24, 1185, sx - 10, 1199), fill=GOLD + (255,))
    d.text((sx, 1192), p_sub, font=sf, fill=DARK_TEXT + (255,), anchor="lm")

    # 4-Node Horizontal Progress Timeline (y=1290..1380 — safely above Reels bottom caption!)
    xs = [165, 415, 665, 915]
    ty = 1310
    d.line([(xs[0], ty), (xs[-1], ty)], fill=GRAY_NODE + (255,), width=7)
    if step > 0:
        d.line([(xs[0], ty), (xs[step], ty)], fill=NAVY + (255,), width=7)

    lf = load_font(17, True)
    for i, nx in enumerate(xs):
        label = phases[i][2].upper()
        if i < step:
            d.ellipse((nx - 17, ty - 17, nx + 17, ty + 17), fill=NAVY + (255,))
        elif i == step:
            d.ellipse((nx - 24, ty - 24, nx + 24, ty + 24), fill=GOLD + (255,))
            d.ellipse((nx - 16, ty - 16, nx + 16, ty + 16), fill=NAVY + (255,))
        else:
            d.ellipse((nx - 16, ty - 16, nx + 16, ty + 16), fill=CREAM_BOT + (255,), outline=GRAY_NODE + (255,), width=5)
        d.text((nx, ty + 42), label, font=lf, fill=(NAVY if i <= step else (110, 114, 122)) + (255,), anchor="mm")

    return im


def render_reel(
    photo_path: str,
    kicker: str,
    headline: str,
    summary: str,
    spoken_script: str,
    out_mp4: str,
    title1: str = "",
    title2: str = "",
    highlight_word: str = "",
    loc_tag: str = "AKTYALITE VERIFYE",
    phases: list[tuple[str, str, str]] | None = None,
):
    vo_wav = str(Path(out_mp4).with_suffix(".vo.wav"))
    dur = max(14.0, min(60.0, generate_voice_zephyr(spoken_script, vo_wav) + 1.2))
    fps = 24
    nf = int(dur * fps) + 1
    photo = Image.open(photo_path).convert("RGB") if photo_path and os.path.exists(photo_path) else None

    if not title1 or not title2:
        words = headline.upper().split()
        mid = max(1, len(words) // 2)
        title1 = " ".join(words[:mid])
        title2 = " ".join(words[mid:]) or "TOUT DETAY YO SOTI!"
    if not highlight_word:
        highlight_word = title2.split()[-1].strip("!?.,")

    if not phases or len(phases) != 4:
        phases = [
            ("SA K FENK PASE A", summary[:62], "NOUVÈL CHO"),
            ("DETAY OFISYÈL YO", "Enfòmasyon verifye nan sous dirèk yo", "DETAY YO"),
            ("ENPAK SOU DOSYE A", "Otorite ak obsèvatè yo ap reyaji", "REYAKSYON"),
            ("SWIV LAROUZE INFO", "Kòmante, like epi pataje videyo sa a", "SWIV NOU"),
        ]

    base = make_static_base(kicker, title1, title2, highlight_word, loc_tag)
    has_susp = SUSPENSE_DEFAULT.exists()

    if has_susp:
        fc = (
            f"[1:a]volume=1.18[voice];"
            f"[2:a]equalizer=f=2200:t=q:w=1.2:g=-4,afade=t=in:st=0:d=0.6,afade=t=out:st={max(1.0, dur-2.0):.2f}:d=2.0,volume=0.18[m];"
            f"[voice][m]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[ao]"
        )
        cmd = [
            FFMPEG, "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
            "-i", vo_wav,
            "-ss", "4", "-stream_loop", "-1", "-t", f"{dur:.2f}", "-i", str(SUSPENSE_DEFAULT),
            "-filter_complex", fc, "-map", "0:v", "-map", "[ao]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(fps),
            "-c:a", "aac", "-b:a", "192k", "-t", f"{dur:.2f}", "-movflags", "+faststart", out_mp4,
        ]
    else:
        cmd = [
            FFMPEG, "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
            "-i", vo_wav,
            "-map", "0:v", "-map", "1:a",
            "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(fps),
            "-c:a", "aac", "-b:a", "192k", "-t", f"{dur:.2f}", "-movflags", "+faststart", out_mp4,
        ]

    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(nf):
        frame = draw_frame(i / fps, dur, base, photo, loc_tag, phases)
        p.stdin.write(frame.tobytes())
    p.stdin.close()
    p.wait()
    if os.path.exists(vo_wav):
        os.remove(vo_wav)
    print(f"Rendered Cream/Navy/Gold Timeline Reel ({dur:.1f}s) -> {out_mp4}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--photo", required=True)
    ap.add_argument("--kicker", required=True)
    ap.add_argument("--headline", required=True)
    ap.add_argument("--summary", required=True)
    ap.add_argument("--script", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--title1", default="")
    ap.add_argument("--title2", default="")
    ap.add_argument("--highlight", default="")
    ap.add_argument("--loc", default="AKTYALITE VERIFYE")
    args = ap.parse_args()
    render_reel(args.photo, args.kicker, args.headline, args.summary, args.script, args.out, args.title1, args.title2, args.highlight, args.loc)
