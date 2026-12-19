"""Larouze INFO Cloud Runner (On-Demand Phone Bot + Hourly Zero-Sport Fresh-Only Batch).

Enforces:
- STRICT FRESHNESS: Only articles published within the last 48 hours (parsed via <pubDate>, sorted newest-first).
  Never falls back to stale/old articles or synthetic/static posts.
- ZERO SPORT: Automatically filters out football/sports stories.
- ANTI-REPETITION: Checks published_history.json before selecting any article.
- MODEL A POSTER + REELS SAFE-AREA VIDEO (Zephyr TTS + Studio Suspense Bed).
"""

import argparse
import datetime
import email.utils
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
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
WIKI_UA = "LarouzeInfoBot/1.0 (https://gaelledorvil6-ship-it.github.io/larouze-info/; contact@larouze.info)"

MAX_AGE_HOURS = 48.0

SPORT_BANNED_RE = re.compile(
    r"\b(football|soccer|fifa|concacaf|uefa|nba|nfl|mlb|nhl|champions\s+league|world\s+cup|"
    r"coupe\s+du\s+monde|ligue\s+1|premier\s+league|la\s+liga|serie\s+a|bundesliga|"
    r"grenadiers|grenadières|grenadye|goal|striker|goalkeeper|playoff|tournament|fc\s)\b",
    re.IGNORECASE,
)

POOLS = [
    [
        ("Haïti sécurité PNH gouvernement", "National Police of Haiti", "SEKIRITE & LETA", "#DC2626", "AYITI • SEKIRITE & LETA"),
        ("Haiti security gang police Prime Minister", "Alix Didier Fils-Aimé", "SEKIRITE & LETA", "#DC2626", "AYITI • SEKIRITE & GOUVÈNMAN"),
        ("Haïti justice conseil sécurité", "Port-au-Prince", "SEKIRITE & LAJISTIS", "#DC2626", "AYITI • LAJISTIS & SEKIRITE"),
    ],
    [
        ("United Nations UN Security Council Secretary-General", "United Nations Headquarters", "DIPLOMASI MONDYAL", "#0284C7", "NASYONZINI • DIPLOMASI"),
        ("Haïti ONU diplomatie", "United Nations", "DIPLOMASI MONDYAL", "#0284C7", "ONU & AYITI • DIPLOMASI"),
        ("world diplomacy summit breaking news", "United Nations Headquarters", "DIPLOMASI MONDYAL", "#0284C7", "DIPLOMASI • LEMOND"),
    ],
    [
        ("NASA space discovery mission", "NASA", "SYANS & LESPAS", "#7C3AED", "NASA • SYANS & LESPAS"),
        ("ESA space telescope astronomy discovery", "European Space Agency", "SYANS & LESPAS", "#7C3AED", "ESA • DEKOUVÈT SYANTIFIK"),
        ("science technology AI breakthrough", "James Webb Space Telescope", "SYANS & TEKNOLOJI", "#7C3AED", "SYANS & TEKNOLOJI"),
    ],
    [
        ("Haïti migrants diaspora États-Unis", "Cap-Haïtien", "DYASPORA & IMIGRASYON", "#D97706", "DYASPORA • IMIGRASYON"),
        ("Haiti economy World Bank IMF recovery", "Economy of Haiti", "EKONOMI & FINANS", "#D97706", "EKONOMI • AYITI"),
        ("global economy central bank inflation", "International Monetary Fund", "EKONOMI MONDYAL", "#D97706", "EKONOMI • FINANS MONDYAL"),
    ],
    [
        ("Haïti humanitaire santé hôpital", "Port-au-Prince", "SANTE & IMANITÈ", "#0D9488", "AYITI • SANTE & IMANITÈ"),
        ("World Health Organization WHO health alert", "World Health Organization", "SANTE MONDYAL", "#0D9488", "OMS • SANTE PIBLIK"),
        ("Caribbean Haiti travel flights border", "Toussaint Louverture International Airport", "TRANSPÒ & SOSYETE", "#0D9488", "AYITI • SOSYETE"),
    ],
]


def clean_text(s: str) -> str:
    s = html.unescape(re.sub(r"<[^>]+>", "", s or ""))
    s = re.sub(r"\s+[-|–—]\s+[^-|–—]{2,45}$", "", s)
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
            return (
                out.replace("Haïti", "Ayiti")
                .replace("Haiti", "Ayiti")
                .replace("Port-au-Prince", "Pòtoprens")
                .replace("Cap-Haïtien", "Okap")
            )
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


def parse_age_hours(pub_raw: str) -> float | None:
    if not pub_raw:
        return None
    try:
        dt = email.utils.parsedate_to_datetime(pub_raw.strip())
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        now = datetime.datetime.now(datetime.timezone.utc)
        return (now - dt).total_seconds() / 3600.0
    except Exception:
        return None


def _parse_rss_items(xml: str, is_gnews: bool) -> list[dict]:
    out = []
    for it in re.findall(r"<item>([\s\S]*?)</item>", xml):
        tm = re.search(r"<title>(?:<!\[CDATA\[)?([\s\S]*?)(?:\]\]>)?</title>", it)
        dm = re.search(r"<description>(?:<!\[CDATA\[)?([\s\S]*?)(?:\]\]>)?</description>", it)
        pm = re.search(r"<pubDate>([\s\S]*?)</pubDate>", it)
        sm = re.search(r"<(?:News:Source|source[^>]*)>([\s\S]*?)</(?:News:Source|source)>", it)
        im = re.search(r"<News:Image>([\s\S]*?)</News:Image>", it)
        lm = re.search(r"<link>([\s\S]*?)</link>", it)

        raw_t = clean_text(tm.group(1)) if tm else ""
        raw_d = clean_text(dm.group(1)) if dm else ""
        if is_gnews or len(raw_d) < 35 or raw_d.lower() in raw_t.lower():
            raw_d = raw_t
        age_h = parse_age_hours(pm.group(1)) if pm else None
        if age_h is None or age_h < -2.0 or age_h > MAX_AGE_HOURS:
            continue
        if not raw_t or len(raw_t) < 18 or SPORT_BANNED_RE.search(raw_t):
            continue

        src = clean_text(sm.group(1)) if sm else "Laprès Entènasyonal"
        img_url = html.unescape(im.group(1).strip()) if im else ""
        link = html.unescape(lm.group(1).strip()) if lm else ""
        if "bing.com/news/apiclick" in link:
            um = re.search(r"url=([^&]+)", link, re.IGNORECASE)
            if um:
                link = urllib.parse.unquote(um.group(1))

        out.append({
            "raw_title": raw_t,
            "raw_desc": raw_d,
            "source": src,
            "age_h": age_h,
            "news_image": img_url,
            "link": link,
        })
    return out


def fetch_fresh_news(query: str, hist: list[str], max_age_hours: float = MAX_AGE_HOURS) -> dict | None:
    """Fetch strictly fresh (<48h) news from Bing News (sorted by date) + Google News (when:2d), newest first."""
    candidates = []
    endpoints = [
        (f"https://www.bing.com/news/search?q={urllib.parse.quote(query)}&qft=sortbydate%3d%221%22&mkt=fr-FR&format=rss", False),
        (f"https://www.bing.com/news/search?q={urllib.parse.quote(query)}&qft=sortbydate%3d%221%22&mkt=en-US&format=rss", False),
        (f"https://news.google.com/rss/search?q={urllib.parse.quote(query + ' when:2d')}&hl=fr&gl=FR&ceid=FR:fr", True),
        (f"https://news.google.com/rss/search?q={urllib.parse.quote(query + ' when:2d')}&hl=en-US&gl=US&ceid=US:en", True),
    ]
    for url, is_gn in endpoints:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            xml = urllib.request.urlopen(req, timeout=8).read().decode("utf-8", errors="ignore")
            candidates.extend(_parse_rss_items(xml, is_gn))
        except Exception:
            pass

    # Filter strictly by age and deduplicate against published history, newest first
    fresh = [c for c in candidates if c["age_h"] <= max_age_hours and not is_dup(c["raw_title"], hist)]
    fresh.sort(key=lambda c: c["age_h"])

    if not fresh:
        return None

    best = fresh[0]
    print(f"[FRESH {best['age_h']:.1f}h ago | {best['source']}] {best['raw_title']}")
    ht_title = translate_ht(best["raw_title"])
    ht_desc = translate_ht(best["raw_desc"]) if best["raw_desc"] != best["raw_title"] else ht_title
    if len(ht_desc) < 120:
        ht_desc = f"{ht_title}. Daprè dènye enfòmasyon ki fenk tonbe nan {best['source']}, dosye sa a ap fè aktyalite a kounye a epi otorite ak obsèvatè yo ap swiv evolisyon an de prè."
    return {
        "raw_title": best["raw_title"],
        "title": ht_title,
        "desc": ht_desc,
        "source": best["source"],
        "age_h": best["age_h"],
        "news_image": best["news_image"],
        "link": best["link"],
    }


def fetch_best_photo(news: dict, wiki_title: str, out_jpg: Path) -> bool:
    # 1. Try article og:image if direct URL
    link = news.get("link") or ""
    if link.startswith("http") and "news.google.com" not in link:
        try:
            req = urllib.request.Request(link, headers={"User-Agent": UA})
            html_txt = urllib.request.urlopen(req, timeout=6).read().decode("utf-8", errors="ignore")
            m = re.search(r'property=["\']og:image["\'][^>]+content=["\'](https?://[^"\']+)["\']', html_txt, re.I) or \
                re.search(r'content=["\'](https?://[^"\']+)["\'][^>]+property=["\']og:image["\']', html_txt, re.I)
            if m and not re.search(r"logo|icon|avatar|flag|default", m.group(1), re.I):
                buf = urllib.request.urlopen(urllib.request.Request(html.unescape(m.group(1)), headers={"User-Agent": UA}), timeout=6).read()
                if len(buf) > 22000:
                    out_jpg.write_bytes(buf)
                    return True
        except Exception:
            pass

    # 2. Try Bing News press image (without &c=7 white padding)
    bimg = (news.get("news_image") or "").replace("http://", "https://")
    if bimg:
        bimg = re.sub(r"&c=\d+", "", bimg)
        try:
            buf = urllib.request.urlopen(urllib.request.Request(bimg, headers={"User-Agent": UA}), timeout=6).read()
            if len(buf) > 18000:
                out_jpg.write_bytes(buf)
                return True
        except Exception:
            pass

    # 3. Try Wikipedia / Wikimedia Commons with compliant User-Agent
    for lang in ("en", "fr"):
        if not wiki_title:
            break
        try:
            u = f"https://{lang}.wikipedia.org/w/api.php?action=query&titles={urllib.parse.quote(wiki_title)}&prop=pageimages&format=json&pithumbsize=1200"
            data = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": WIKI_UA}), timeout=8).read().decode("utf-8"))
            for p in (data.get("query", {}).get("pages", {}) or {}).values():
                src = (p.get("thumbnail") or {}).get("source")
                if src:
                    buf = urllib.request.urlopen(urllib.request.Request(src, headers={"User-Agent": WIKI_UA}), timeout=8).read()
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


def publish_story(news: dict, wiki_hint: str, badge: str, badge_color: str, kicker: str, chat_id: str, make_reel: bool, hist: list[str], out_dir: Path, idx: int):
    t1, t2 = split_headline(news["title"])
    raw_jpg = out_dir / f"raw_{idx}.jpg"
    poster_jpg = out_dir / f"afish_{idx}.jpg"
    if not fetch_best_photo(news, wiki_hint, raw_jpg):
        raw_jpg = LOGO_FILE

    summary = f"{news['title']} • Sous: {news['source']} • Kòmante opinyon w!"
    subprocess.run([
        "python3" if os.name != "nt" else "py",
        *(["-3.12"] if os.name == "nt" else []),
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
    tg_send_photo(chat_id, poster_jpg, f"📰 LAROUZE INFO (FRESH {int(round(news['age_h']))}h • {idx}/5) : {t1} {t2}")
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
        topic = args.topic.strip()
        news = fetch_fresh_news(topic, hist, max_age_hours=72.0)
        if not news:
            tg_send_msg(args.chat_id, f"⚠️ Pa gen okenn nouvèl fre (nan dènye 72 èdtan yo) ki jwenn pou \"{topic}\". Voye yon lòt sijè!")
            return
        publish_story(news, topic, "FLASH INFO", "#DC2626", "LAROUZE INFO • FRESH", args.chat_id, True, hist, out_dir, 1)
        return

    seed = int(time.time() // 3600)
    sent = 0
    for i, pool in enumerate(POOLS):
        # Try rotating queries in this pool until we find a genuinely fresh (<48h) unread article
        for offset in range(len(pool)):
            q, wiki, badge, col, kicker = pool[(seed + i + offset) % len(pool)]
            news = fetch_fresh_news(q, hist, max_age_hours=MAX_AGE_HOURS)
            if news:
                publish_story(news, wiki, badge, col, kicker, args.chat_id, sent == 0, hist, out_dir, sent + 1)
                sent += 1
                break
        else:
            print(f"[SKIP] No fresh (<{MAX_AGE_HOURS}h) unread news found in pool {i + 1}; refusing to send stale news.")


if __name__ == "__main__":
    main()
