import sys
import os
from PIL import Image, ImageDraw, ImageFont

def hex_to_rgb(h):
    h = h.lstrip('#')
    if len(h) == 6:
        return tuple(int(h[i:i+2], 16) for i in (0, 2, 4))
    return (220, 38, 38)

def load_font(size, bold=True):
    candidates = [
        "C:/Windows/Fonts/ariblk.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()

def wrap_text(draw, text, font, max_width):
    words = text.split()
    lines = []
    cur = ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=font) <= max_width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

def main():
    if len(sys.argv) < 10:
        print("Usage: render_model_a.py <photo> <out> <logo> <badge> <badgeColor> <kicker> <t1> <t2> <summary>")
        sys.exit(1)

    photo_path, out_path, logo_path, badge_text, badge_color, kicker, t1, t2, summary = sys.argv[1:10]
    W, H = 1080, 1350
    base = Image.new("RGBA", (W, H), (6, 10, 20, 255))

    # 1. Full-bleed Hero Photo (0..1040)
    if os.path.exists(photo_path):
        try:
            photo = Image.open(photo_path).convert("RGB")
            pw, ph = photo.size
            tgt_w, tgt_h = W, 1040
            src_ratio = pw / float(ph)
            tgt_ratio = tgt_w / float(tgt_h)
            if src_ratio > tgt_ratio:
                sh = ph
                sw = int(ph * tgt_ratio)
                sx = (pw - sw) // 2
                sy = 0
            else:
                sw = pw
                sh = int(pw / tgt_ratio)
                sx = 0
                sy = (ph - sh) // 3
            cropped = photo.crop((sx, sy, sx + sw, sy + sh)).resize((tgt_w, tgt_h), Image.Resampling.LANCZOS)
            base.paste(cropped.convert("RGBA"), (0, 0))
        except Exception as e:
            print("Photo load warning:", e)

    # 2. Top & Bottom Cinematic Gradients
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    for y in range(0, 200):
        alpha = int(200 * (1.0 - y / 200.0))
        odraw.line([(0, y), (W, y)], fill=(0, 0, 0, alpha))
    for y in range(440, 1040):
        alpha = int(255 * ((y - 440) / 600.0))
        odraw.line([(0, y), (W, y)], fill=(6, 10, 20, alpha))
    odraw.rectangle([0, 1040, W, H], fill=(6, 10, 20, 255))
    base = Image.alpha_composite(base, overlay)

    draw = ImageDraw.Draw(base)

    # 3. Top-Left Brand Pill
    pill_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pdraw = ImageDraw.Draw(pill_layer)
    pdraw.rounded_rectangle([45, 40, 415, 122], radius=24, fill=(15, 23, 42, 220), outline=(255, 255, 255, 85), width=2)

    # 4. Top-Right Category Pill
    b_rgb = hex_to_rgb(badge_color)
    pdraw.rounded_rectangle([720, 46, 1035, 102], radius=20, fill=(b_rgb[0], b_rgb[1], b_rgb[2], 255), outline=(255, 255, 255, 110), width=2)
    base = Image.alpha_composite(base, pill_layer)
    draw = ImageDraw.Draw(base)

    if os.path.exists(logo_path):
        try:
            logo = Image.open(logo_path).convert("RGBA").resize((64, 64), Image.Resampling.LANCZOS)
            base.paste(logo, (56, 49), logo)
        except Exception:
            pass

    f_brand_title = load_font(23, True)
    f_brand_sub = load_font(14, True)
    draw.text((130, 52), "LAROUZE INFO", font=f_brand_title, fill=(255, 255, 255, 255))
    draw.text((132, 86), "AKTYALITE & ENSPIRASYON", font=f_brand_sub, fill=(251, 191, 36, 255))

    f_tag = load_font(19, True)
    b_up = badge_text.upper()
    tw = draw.textlength(b_up, font=f_tag)
    draw.text((720 + (315 - tw) / 2, 62), b_up, font=f_tag, fill=(255, 255, 255, 255))

    # 5. Kicker
    f_kicker = load_font(20, True)
    draw.text((50, 810), kicker.upper(), font=f_kicker, fill=(251, 191, 36, 255))

    # 6. Auto-Fitted Headlines (Line 1 White, Line 2 Gold - NEVER truncated!)
    for idx, (line_txt, y_pos, col) in enumerate([(t1.upper(), 855, (255, 255, 255, 255)), (t2.upper(), 920, (251, 191, 36, 255))]):
        sz = 45
        f_h = load_font(sz, True)
        while sz > 24 and draw.textlength(line_txt, font=f_h) > 980:
            sz -= 2
            f_h = load_font(sz, True)
        draw.text((50, y_pos), line_txt, font=f_h, fill=col)

    # 7. Divider
    draw.line([(50, 1015), (1030, 1015)], fill=(255, 255, 255, 45), width=2)

    # 8. Wrapped Summary
    f_sub = load_font(29, False)
    sub_lines = wrap_text(draw, summary, f_sub, 980)[:3]
    sy = 1040
    for sl in sub_lines:
        draw.text((50, sy), sl, font=f_sub, fill=(226, 232, 240, 255))
        sy += 38

    # 9. Footer Bar
    f_foot = load_font(18, True)
    draw.text((50, 1265), "LAROUZE INFO  |  AKTYALITE & ENSPIRASYON", font=f_foot, fill=(56, 189, 248, 255))
    cta = "LI TOUT DETAY YO NAN POST LA  >>>"
    cw = draw.textlength(cta, font=f_foot)
    draw.text((1030 - cw, 1265), cta, font=f_foot, fill=(251, 191, 36, 255))

    base.convert("RGB").save(out_path, "JPEG", quality=95)
    print("Saved Model A poster:", out_path)

if __name__ == "__main__":
    main()
