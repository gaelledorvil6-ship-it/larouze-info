# LAROUZE INFO — Cloud Studio & Editorial Rules (for Antigravity Cloud / Mobile)

## 1. Editorial Standards (NON-NEGOTIABLE)
- **Language**: 100% authentic, natural Haitian Creole (Kreyòl Ayisyen). Never leave untranslated English/French headlines or HTML entities (`&#233;`).
- **ZERO SPORT**: Never publish sports or football news. Focus exclusively on:
  1. Sekirite & Politik Ayiti
  2. Diplomasi & Lajistis Mondyal
  3. Syans, Lespas & Teknoloji
  4. Ekonomi, Finans & Dyaspora Ayisyèn
  5. Sante, Imanitè & Sosyete
- **Post Format**: Strictly **ONE `📌`** per Facebook post, followed by an engaging question (`👇`), CTA (`📲 Swiv paj Larouze INFO...`), and clean hashtags.
- **Anti-Repetition**: Always check `published_history.json` before choosing topics and append newly published titles.

## 2. Visual & Motion Graphics Standards
- **Model A Posters (1080×1350)**: Render with `python3 cloud_studio/render_poster.py <photo> <out> assets/larouze_logo.jpg <badge> <badgeColor> <kicker> <t1> <t2> <summary>`. Always use full-bleed verified photos (Wikimedia/Wikipedia with compliant User-Agent or press `og:image`, never watermarked or white-padded thumbnails).
- **Reels Safe-Area Broadcast Videos (1080×1920)**: Render with `python3 cloud_studio/render_reel_larouze.py --photo <jpg> --kicker <k> --headline <h> --summary <s> --script <creole_script> --out <mp4>`.
  - **NEVER cover the speaker's face**: Motion graphics & headlines sit in the upper safe zone (`y=110..650`, 100% above TikTok/Facebook Reels description & UI), while the presenter (`assets/larouze_host_loop.mp4`) sits cleanly centered below (`y=650..1920`).
  - **Voiceover**: Gemini TTS voice **`Zephyr`** (`cloud_studio/tts_zephyr.py`, uses `GEMINI_API_KEY`, auto-falls back to `edge-tts`).
  - **Suspense Audio**: Real studio suspense bed `assets/crypto_suspense.mp3` mixed underneath (`volume=0.20`, EQ-carved at `2.2 kHz`).

## 3. Quick Commands (Antigravity Cloud / Linux)
- Hourly 5-post batch + 1 Zephyr Broadcast Reel:
  `python3 cloud_studio/run_cloud_job.py --mode batch`
- Single on-demand topic (Poster + Creole Post + Zephyr Reel):
  `python3 cloud_studio/run_cloud_job.py --mode single --topic "<topic>"`
