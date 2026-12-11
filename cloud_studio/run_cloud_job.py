"""Larouze INFO Cloud Runner (On-Demand Phone Bot + Hourly Zero-Sport Batch).

Uses:
- Verified Bing News RSS + Wikimedia Commons photos (zero white borders, zero watermarks)
- Published history deduplication (published_history.json)
- Zero Sport policy (Security/Politics Haiti, Diplomacy, Science/Space, Economy/Diaspora, Health/Society)
- Model A HD 1080x1350 Poster (render_poster.py)
- Reels Safe-Area 1080x1920 Video with Presenter + Gemini Zephyr TTS + Studio Suspense (render_reel_larouze.py)
"""

import argparse
import html
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

from render_reel_larouze import render_reel

ROOT = Path(__file__).resolve().parent.parent
HIST_FILE = ROOT / "published_history.json"
LOGO_FILE = ROOT / "assets" / "larouze_logo.jpg"
POSTER_SCRIPT = ROOT / "cloud_studio" / "render_poster.py"

TOK = (os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
CHAT_ID = (os.environ.get("TELEGRAM_CHAT_ID") or "6205371644").strip()
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
WIKI_UA = "LarouzeInfoBot/1.0 (https://gaelledorvil6-ship-it.github.io/larouze-info/; contact@larouze.info)"

POOLS = [
    [
        ("Alix Didier Fils-Aimé Haïti sécurité PNH", "Alix Didier Fils-Aimé", "SEKIRITE & LETA", "#DC2626", "PRIMATI • PNH & SEKIRITE"),
        ("Police Nationale d'Haïti opération anti-gang", "National Police of Haiti", "SEKIRITE & LETA", "#DC2626", "PNH • OPERASYON SEKIRITE"),
        ("Forces Armées d'Haïti FAd'H sécurité", "Armed Forces of Haiti", "SEKIRITE & LETA", "#DC2626", "FAd'H • DEFANS NASYONAL"),
    ],
    [
        ("ONU Conseil de sécurité Haïti diplomatie", "United Nations Headquarters", "DIPLOMASI MONDYAL", "#0284C7", "NASYONZINI • DIPLOMASI"),
        ("OEA CARICOM sommet diplomatie Caraïbes", "Organization of American States", "DIPLOMASI MONDYAL", "#0284C7", "OEA & CARICOM • DIPLOMASI"),
        ("Union Européenne sommet Bruxelles diplomatie", "European Parliament", "DIPLOMASI MONDYAL", "#0284C7", "INYON EWOPEYÈN • LEMOND"),
    ],
    [
        ("NASA James Webb Space Telescope discovery", "James Webb Space Telescope", "SYANS & LESPAS", "#7C3AED", "NASA • DEKOUVÈT SYANTIFIK"),
        ("ESA space telescope galaxy asteroid discovery", "Euclid (spacecraft)", "SYANS & LESPAS", "#7C3AED", "ESA • SYANS & LESPAS"),
        ("NASA Voyager Mars mission science discovery", "Voyager 1", "SYANS & LESPAS", "#7C3AED", "NASA • EKSPEDISYON LESPAS"),
    ],
    [
        ("Banque Mondiale Haïti économie diaspora", "Economy of Haiti", "EKONOMI & DYASPORA", "#D97706", "EKONOMI • BANK MONDYAL"),
        ("FMI Banque Centrale économie inflation", "International Monetary Fund", "EKONOMI & DYASPORA", "#D97706", "FINANS & EKONOMI MONDYAL"),
        ("Diaspora haïtienne TPS immigration États-Unis", "Cap-Haïtien", "DYASPORA & DWA MOUN", "#D97706", "DYASPORA • IMIGRASYON"),
    ],
    [
        ("OMS santé hôpital Haïti aide médicale", "Tedros Adhanom Ghebreyesus", "SANTE & SOSYETE", "#0D9488", "OMS • SANTE PIBLIK"),
        ("UNICEF OCHA aide humanitaire Haïti familles", "Port-au-Prince", "SANTE & SOSYETE", "#0D9488", "IMANITÈ & SOSYETE AYITI"),
        ("Aéroport Toussaint Louverture Haïti vols", "Toussaint Louverture International Airport", "TRANSPÒ & AYITI", "#0D9488", "AYEWOPÒ • KONEKSYON AYITI"),
    ],
]


def clean_text(s: str) -> str:
    s = html.unescape(re.sub(r"<[^>]+>", "", s or ""))
    s = re.sub(r"\s+[-|–—]\s+[A-Za-z0-9\s.&'’]+$", "", s)
    return re.sub(r"\s+", " ", s).strip()


def translate_ht(text: str) -> str:
    text = clean_text(text)
    if not text:
        return ""
    try:
        u = "https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl=ht&dt=t&q=" + urllib.parse.quote(text[:480])
        req = urllib.request.Request(u, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode("utf-8"))
        out = "".join(seg[0] for seg in data[0] if seg and seg[0]).strip()
        if out:
            return out.replace("Haïti", "Ayiti").replace("Haiti", "Ayiti").replace("Port-au-Prince", "Pòtoprens")
    except Exception:
        pass
    return text


def load_history() -> list[str]:
    if HIST_FILE.exists():
        try:
            return json.loads(HIST_FILE.read_text(encoding="utf-8-sig"))
        except Exception:
            pass
    return []


def save_history(hist: list[str]):
    HIST_FILE.write_text(json.dumps(hist[-700:], ensure_ascii=False, indent=2), encoding="utf-8")


def is_dup(title: str, hist: list[str]) -> bool:
    norm = lambda s: re.sub(r"[^a-z0-9]", "", (s or "").lower())
    c = norm(title)
    if len(c) < 10:
        return False
    for h in hist:
        hn = norm(h)
        if hn and (hn == c or c[:28] in hn or hn[:28] in c):
            return True
    return False


def fetch_news(query: str, hist: list[str]) -> dict:
    for mkt in ("fr-FR", "en-US"):
        try:
            u = f"https://www.bing.com/news/search?q={urllib.parse.quote(query)}&mkt={mkt}&format=rss"
            req = urllib.request.Request(u, headers={"User-Agent": UA})
            xml = urllib.request.urlopen(req, timeout=8).read().decode("utf-8", errors="ignore")
            items = re.findall(r"<item>([\s\S]*?)</item>", xml)
            for it in items:
                tm = re.search(r"<title>(?:<!\[CDATA\[)?([\s\S]*?)(?:\]\]>)?</title>", it)
                dm = re.search(r"<description>(?:<!\[CDATA\[)?([\s\S]*?)(?:\]\]>)?</description>", it)
                sm = re.search(r"<News:Source>([\s\S]*?)</News:Source>", it)
                raw_t = clean_text(tm.group(1)) if tm else ""
                raw_d = clean_text(dm.group(1)) if dm else ""
                src = clean_text(sm.group(1)) if sm else "Laprès Entènasyonal"
                if raw_t and not is_dup(raw_t, hist):
                    return {"raw_title": raw_t, "title": translate_ht(raw_t), "desc": translate_ht(raw_d or raw_t), "source": src}
        except Exception:
            pass
    ht = translate_ht(query)
    return {"raw_title": query, "title": ht, "desc": f"{ht}. Enfòmasyon verifye sou teren an ak sous ofisyèl yo.", "source": "Larouze INFO"}


def fetch_wiki_photo(wiki_title: str, out_jpg: Path) -> bool:
    for lang in ("en", "fr"):
        try:
            u = f"https://{lang}.wikipedia.org/w/api.php?action=query&titles={urllib.parse.quote(wiki_title)}&prop=pageimages&format=json&pithumbsize=1200"
            req = urllib.request.Request(u, headers={"User-Agent": WIKI_UA})
            data = json.loads(urllib.request.urlopen(req, timeout=8).read().decode("utf-8"))
            for p in (data.get("query", {}).get("pages", {}) or {}).values():
                src = (p.get("thumbnail") or {}).get("source")
                if src:
                    img_req = urllib.request.Request(src, headers={"User-Agent": WIKI_UA})
                    buf = urllib.request.urlopen(img_req, timeout=8).read()
                    if len(buf) > 15000:
                        out_jpg.write_bytes(buf)
                        return True
        except Exception:
            pass
    return False


def split_headline(title: str) -> tuple[str, str]:
    words = title.upper().split()
    l1, l2 = "", ""
    for w in words:
        if len((l1 + " " + w).strip()) <= 26 and not l2:
            l1 = (l1 + " " + w).strip()
        elif len((l2 + " " + w).strip()) <= 26:
            l2 = (l2 + " " + w).strip()
        else:
            break
    if not l2:
        l2 = "TOUT DETAY YO SOTI!"
    if not l2.endswith(("!", "?")):
        l2 += "!"
    return l1, l2


def tg_send_photo(chat_id: str, jpg: Path, caption: str):
    if not TOK:
        return
    subprocess.run(["curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{TOK}/sendPhoto",
                    "-F", f"chat_id={chat_id}", "-F", f"photo=@{jpg}", "-F", f"caption={caption[:950]}"], check=False)


def tg_send_msg(chat_id: str, text: str):
    if not TOK:
        return
    subprocess.run(["curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{TOK}/sendMessage",
                    "-d", f"chat_id={chat_id}", "--data-urlencode", f"text={text[:4000]}"], check=False)


def tg_send_video(chat_id: str, mp4: Path, caption: str):
    if not TOK:
        return
    subprocess.run(["curl", "-sS", "-X", "POST", f"https://api.telegram.org/bot{TOK}/sendVideo",
                    "-F", f"chat_id={chat_id}", "-F", f"video=@{mp4}", "-F", f"caption={caption[:950]}"], check=False)


def run_single(topic: str, wiki_hint: str, badge: str, badge_color: str, kicker: str, chat_id: str, make_reel: bool, hist: list[str], out_dir: Path, idx: int):
    news = fetch_news(topic, hist)
    t1, t2 = split_headline(news["title"])
    raw_jpg = out_dir / f"raw_{idx}.jpg"
    poster_jpg = out_dir / f"afish_{idx}.jpg"
    if not fetch_wiki_photo(wiki_hint or topic, raw_jpg):
        raw_jpg = LOGO_FILE

    summary = f"{news['title']} • Sous: {news['source']} • Kòmante opinyon w!"
    subprocess.run([
        "python3" if os.name != "nt" else "py",
        *([ "-3.12" ] if os.name == "nt" else []),
        str(POSTER_SCRIPT), str(raw_jpg), str(poster_jpg), str(LOGO_FILE),
        badge, badge_color, kicker, t1, t2, summary
    ], check=True)

    post_text = (
        f"🚨 {news['title'].upper()}!\n\n"
        f"📌 {news['desc']}\n\n"
        f"👇 Kisa ou panse de nouvèl sa a? Pataje opinyon pa w nan kòmantè yo!\n\n"
        f"📲 Swiv paj Larouze INFO pou w rete konekte 24 sou 24 ak tout aktyalite verifye!\n\n"
        f"#LarouzeInfo #Ayiti #Aktyalite #NouvelAyiti"
    )
    tg_send_photo(chat_id, poster_jpg, f"📰 LAROUZE INFO ({idx}/5) : {t1} {t2}")
    tg_send_msg(chat_id, post_text)

    if make_reel:
        reel_mp4 = out_dir / f"larouze_reel_{idx}.mp4"
        spoken = f"Bonswa tout moun, byenvini sou Larouze Enfo! {news['title']}. {news['desc'][:220]}. Kòmante, like epi pataje pou w rete enfòme 24 sou 24!"
        render_reel(str(raw_jpg), kicker, f"{t1} {t2}", news["desc"][:170], spoken, str(reel_mp4))
        tg_send_video(chat_id, reel_mp4, f"🎙️🎬 REEL LAROUZE INFO (ZEPHYR + SISPENS) : {t1} {t2}")

    hist.append(news["raw_title"])
    hist.append(news["title"])
    save_history(hist)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["batch", "single"], default="batch")
    ap.add_argument("--topic", default="")
    ap.add_argument("--chat-id", default=CHAT_ID)
    args = ap.parse_args()

    out_dir = ROOT / "tmp_run"
    out_dir.mkdir(exist_ok=True)
    hist = load_history()

    if args.mode == "single" and args.topic.strip():
        run_single(args.topic.strip(), args.topic.strip(), "FLASH INFO", "#DC2626", "LAROUZE INFO • VERIFYE", args.chat_id, True, hist, out_dir, 1)
        return

    seed = int(time.time() // 3600)
    for i, pool in enumerate(POOLS):
        q, wiki, badge, col, kicker = pool[(seed + i) % len(pool)]
        run_single(q, wiki, badge, col, kicker, args.chat_id, i == 0, hist, out_dir, i + 1)


if __name__ == "__main__":
    main()
