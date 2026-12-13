import fs from 'fs';
import path from 'path';
import { execFileSync } from 'child_process';
import { fileURLToPath } from 'url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const TOKEN = process.env.TELEGRAM_BOT_TOKEN || '9175279830:AAEmFqUuaLmqL42LFfDUKGX12VMd4DZmzRE';
const DEFAULT_CHAT_ID = process.env.TELEGRAM_CHAT_ID || '6205371644';
const API_BASE = `https://api.telegram.org/bot${TOKEN}`;
const FILE_BASE = `https://api.telegram.org/file/bot${TOKEN}`;
const CURL_BIN = process.platform === 'win32' ? 'curl.exe' : 'curl';
const USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36';
const WIKI_UA = 'LarouzeInfoBot/1.0 (https://gaelledorvil6-ship-it.github.io/larouze-info/; contact@larouze.info)';

const WORK_DIR = process.cwd();
const HISTORY_PATH = path.join(__dirname, 'published_history.json');

let lastUserTextTopic = '';
let lastUserTextTime = 0;
let lastUserMediaFrame = '';
let lastUserMediaTime = 0;

const KEYBOARD = {
  keyboard: [
    [{ text: "📰 Voye 5 Post Tou Nèf (San Repetisyon)" }],
    [{ text: "📱 Louvri Studio Mobil" }, { text: "ℹ️ Kijan pou m fè 1 Afish" }]
  ],
  resize_keyboard: true,
  is_persistent: true
};

function decodeHtml(str) {
  if (!str) return '';
  return str
    .replace(/&amp;/gi, '&')
    .replace(/&#(\d+);?/g, (_, dec) => String.fromCharCode(Number(dec)))
    .replace(/&#x([0-9a-fA-F]+);?/g, (_, hex) => String.fromCharCode(parseInt(hex, 16)))
    .replace(/&lt;/gi, '<')
    .replace(/&gt;/gi, '>')
    .replace(/&quot;/gi, '"')
    .replace(/&apos;/gi, "'")
    .replace(/&#39;/g, "'")
    .replace(/&rsquo;/gi, "'")
    .replace(/&lsquo;/gi, "'")
    .replace(/&rdquo;/gi, '"')
    .replace(/&ldquo;/gi, '"')
    .replace(/&ndash;/gi, '-')
    .replace(/&mdash;/gi, '-')
    .replace(/&nbsp;/gi, ' ')
    .replace(/&eacute;/gi, 'é')
    .replace(/&egrave;/gi, 'è')
    .replace(/&ecirc;/gi, 'ê')
    .replace(/&agrave;/gi, 'à')
    .replace(/&ocirc;/gi, 'ô')
    .replace(/&icirc;/gi, 'î')
    .replace(/&iuml;/gi, 'ï')
    .replace(/&ccedil;/gi, 'ç')
    .replace(/<[^>]+>/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

function cleanSourceSuffix(title) {
  return decodeHtml(title)
    .replace(/\s+[-|–—]\s+[A-Za-z0-9\s.&'’]+$/g, '')
    .replace(/^By\s+[A-Za-z\s.]+\s*/i, '')
    .trim();
}

function polishCreoleTerms(str) {
  if (!str) return '';
  return decodeHtml(str)
    .replace(/\bHaïti\b/gi, 'Ayiti')
    .replace(/\bHaiti\b/gi, 'Ayiti')
    .replace(/\bHaitian(s)?\b/gi, 'Ayisyen')
    .replace(/\bHaïtien(ne)?s?\b/gi, 'Ayisyen')
    .replace(/\bPort-au-Prince\b/gi, 'Pòtoprens')
    .replace(/\bCap-Haïtien\b/gi, 'Okap')
    .replace(/\bÉtats-Unis\b/gi, 'Etazini')
    .replace(/\bUnited States\b/gi, 'Etazini')
    .replace(/\bUSA\b/gi, 'Etazini')
    .replace(/\bvs\.?\b/gi, 'kont')
    .replace(/\bHow to watch,?\s*stream\b/gi, 'Kijan pou w swiv an dirèk')
    .replace(/\bHow to watch\b/gi, 'Kijan pou w swiv')
    .replace(/\bquarterfinal(s)?\b/gi, 'ka de final')
    .replace(/\bLeg 1\b/gi, 'premye match')
    .replace(/\bNations League\b/gi, 'Lig Nasyon yo')
    .replace(/\bLittle Red Dots\b/gi, 'Ti Pwen Wouj yo')
    .replace(/\bWebb's\b/gi, 'Teleskòp James Webb')
    .replace(/\bPrime Minister\b/gi, 'Premye Minis')
    .replace(/\bPremier ministre\b/gi, 'Premye Minis')
    .replace(/\bSecurity Council\b/gi, 'Konsèy Sekirite')
    .replace(/\bUnited Nations\b/gi, 'Nasyonzini')
    .replace(/\bWorld Bank\b/gi, 'Bank Mondyal')
    .replace(/[_—–]/g, ' ')
    .replace(/\s+-\s+/g, ', ')
    .replace(/\s+/g, ' ')
    .trim();
}

function loadHistory() {
  try {
    if (fs.existsSync(HISTORY_PATH)) {
      return JSON.parse(fs.readFileSync(HISTORY_PATH, 'utf-8').replace(/^\uFEFF/, ''));
    }
  } catch (e) {}
  return [];
}

function saveHistory(list) {
  try {
    const trimmed = list.slice(-600);
    fs.writeFileSync(HISTORY_PATH, JSON.stringify(trimmed, null, 2), 'utf-8');
  } catch (e) {}
}

function isAlreadyPublished(candidateTitle, candidateUrl, historyList) {
  const norm = (s) => (s || '').toLowerCase().replace(/[^a-z0-9]/g, '');
  const cNorm = norm(candidateTitle);
  if (!cNorm || cNorm.length < 8) return false;
  for (const h of historyList) {
    const hNorm = norm(h);
    if (!hNorm) continue;
    if (hNorm === cNorm || hNorm.includes(cNorm.substring(0, 28)) || cNorm.includes(hNorm.substring(0, 28))) {
      return true;
    }
    if (candidateUrl && h === candidateUrl) return true;
  }
  return false;
}

async function translateSingle(text, sl, tl) {
  try {
    const url = `https://translate.googleapis.com/translate_a/single?client=gtx&sl=${sl}&tl=${tl}&dt=t&q=${encodeURIComponent(text)}`;
    const res = await fetch(url, { headers: { 'User-Agent': USER_AGENT }, signal: AbortSignal.timeout(6000) });
    if (res.ok) {
      const data = await res.json();
      if (Array.isArray(data) && Array.isArray(data[0])) {
        return data[0].map(x => x[0]).join('').trim();
      }
    }
  } catch (e) {}
  return '';
}

async function translateText(rawText, targetLang = 'ht') {
  const text = cleanSourceSuffix(rawText);
  if (!text) return '';

  const isFrench = /[éèêàùçîïô]|(\b(une|des|les|dans|pour|avec|sur|par|est|sont|plus|contre|après|selon)\b)/i.test(text);
  const primarySl = targetLang === 'ht' ? (isFrench ? 'fr' : 'en') : 'auto';

  let out = await translateSingle(text, primarySl, targetLang);
  if (!out || out.toLowerCase() === text.toLowerCase()) {
    const altSl = primarySl === 'en' ? 'fr' : 'en';
    out = await translateSingle(text, altSl, targetLang);
  }
  if (!out) {
    out = await translateSingle(text, 'auto', targetLang);
  }

  if (out) {
    return targetLang === 'ht' ? polishCreoleTerms(out) : out;
  }
  return targetLang === 'ht' ? polishCreoleTerms(text) : text;
}

function splitIntoTwoCleanLines(title, maxLen = 28) {
  const clean = polishCreoleTerms(cleanSourceSuffix(title)).toUpperCase().replace(/[«»"“”]/g, '').replace(/\s+/g, ' ').trim();
  const words = clean.split(' ');
  let line1 = '';
  let line2 = '';
  let onLine1 = true;

  for (const w of words) {
    if (onLine1) {
      if (!line1) {
        line1 = w;
      } else if ((line1 + ' ' + w).length <= maxLen) {
        line1 += ' ' + w;
      } else {
        onLine1 = false;
        line2 = w;
      }
    } else {
      if ((line2 + ' ' + w).length <= maxLen) {
        line2 += ' ' + w;
      } else {
        break;
      }
    }
  }

  if (!line2) {
    const w1 = line1.split(' ');
    if (w1.length >= 2) {
      const mid = Math.ceil(w1.length / 2);
      line1 = w1.slice(0, mid).join(' ');
      line2 = w1.slice(mid).join(' ');
    } else {
      line2 = 'TOUT DETAY YO SOTI!';
    }
  }

  if (!line2.endsWith('!') && !line2.endsWith('?')) line2 += '!';
  return { t1: line1, t2: line2 };
}

async function sendText(chatId, text) {
  try {
    await fetch(`${API_BASE}/sendMessage`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chat_id: chatId, text: decodeHtml(text), reply_markup: KEYBOARD })
    });
  } catch (e) {}
}

async function sendPhotoAndPost(chatId, imgPath, caption, postText) {
  const safeCaption = decodeHtml(caption).replace(/;/g, ' -').substring(0, 950);
  try {
    execFileSync(CURL_BIN, [
      '-s', '-X', 'POST', `${API_BASE}/sendPhoto`,
      '-F', `chat_id=${chatId}`,
      '-F', `photo=@${imgPath}`,
      '-F', `caption=${safeCaption}`
    ]);
  } catch (e) {}

  if (postText) {
    await sendText(chatId, postText);
  }
}

async function sendVideoReel(chatId, videoPath, caption) {
  const safeCaption = decodeHtml(caption).replace(/;/g, ' -').substring(0, 950);
  try {
    execFileSync(CURL_BIN, [
      '-s', '-X', 'POST', `${API_BASE}/sendVideo`,
      '-F', `chat_id=${chatId}`,
      '-F', `video=@${videoPath}`,
      '-F', `caption=${safeCaption}`
    ]);
  } catch (e) {}
}

function renderCloudPoster(photoPath, outPath, meta) {
  const pyScript = path.join(__dirname, 'render_model_a.py');
  const logoPath = path.join(__dirname, 'larouze_logo.jpg');
  const pyBin = process.platform === 'win32' ? 'python' : 'python3';

  if (fs.existsSync(pyScript)) {
    try {
      execFileSync(pyBin, [
        pyScript,
        photoPath,
        outPath,
        logoPath,
        decodeHtml(meta.badge || 'FLASH INFO'),
        meta.badgeColor || '#DC2626',
        decodeHtml(meta.kicker || 'AKTYALITE VERIFYE'),
        decodeHtml(meta.t1),
        decodeHtml(meta.t2),
        decodeHtml(meta.sum1 || 'Enfòmasyon verifye 100% sou Ayiti ak lemond • Kòmante opinyon w!')
      ], { stdio: 'ignore' });
      if (fs.existsSync(outPath)) return;
    } catch (e) {
      console.error('Python Pillow render fallback:', e.message);
    }
  }
}

async function renderBrandedVideoReel(inVideoPath, outVideoPath, meta) {
  const linuxFont = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf';
  const winFont = 'C\\:/Windows/Fonts/ariblk.ttf';
  const fontArg = fs.existsSync(linuxFont) ? `:fontfile=${linuxFont}` : (process.platform === 'win32' ? `:fontfile='${winFont}'` : '');
  const esc = (s) => decodeHtml(s).replace(/['":\\]/g, '');
  const t1 = esc(meta.t1);
  const t2 = esc(meta.t2);
  const badge = esc(meta.badge || 'FLASH INFO');

  const ts = Date.now();
  const voMp3 = path.join(WORK_DIR, `cloud_vo_${ts}.mp3`);
  let hasVo = false;
  try {
    const elKey = process.env.ELEVENLABS_API_KEY || 'sk_9421b60ef82310b78ec36bf306e1641eade46ef54a249ee8';
    const voiceId = 'm5U7XCsc8v988k2RJAqN'; // Manon (French Female News Anchor Voice)
    const voScript = `Bonswa tout moun, byenvini nan gran jounal Larouze Enfo! ${t1} ${t2}. ${decodeHtml(meta.sum1 || '')}. Swiv Larouze Enfo pou w rete konekte 24 sou 24 ak tout nouvèl verifye!`;
    const res = await fetch(`https://api.elevenlabs.io/v1/text-to-speech/${voiceId}?output_format=mp3_44100_128`, {
      method: 'POST',
      headers: { 'xi-api-key': elKey, 'Content-Type': 'application/json' },
      body: JSON.stringify({
        text: voScript,
        model_id: 'eleven_multilingual_v2',
        voice_settings: { stability: 0.52, similarity_boost: 0.84, style: 0.28, use_speaker_boost: true }
      })
    });
    if (res.ok) {
      const buf = Buffer.from(await res.arrayBuffer());
      if (buf.length > 1000) {
        fs.writeFileSync(voMp3, buf);
        hasVo = true;
      }
    }
  } catch (e) {}

  const vf = [
    `scale=1080:1920:force_original_aspect_ratio=increase`,
    `crop=1080:1920`,
    `drawbox=x=0:y=0:w=1080:h=340:color=0x050c18@0.88:t=fill`,
    `drawbox=x=0:y=340:w=1080:h=6:color=0xfbbf24:t=fill`,
    `drawbox=x=60:y=60:w=280:h=55:color=0xdc2626:t=fill`,
    `drawtext=text='${badge}'${fontArg}:fontcolor=white:fontsize=26:x=80:y=75`,
    `drawtext=text='LAROUZE INFO'${fontArg}:fontcolor=0x38bdf8:fontsize=28:x=370:y=74`,
    `drawtext=text='${t1}'${fontArg}:fontcolor=white:fontsize=44:x=60:y=155`,
    `drawtext=text='${t2}'${fontArg}:fontcolor=0xfbbf24:fontsize=44:x=60:y=220`,
    `drawbox=x=0:y=1760:w=1080:h=160:color=0x050c18@0.90:t=fill`,
    `drawbox=x=0:y=1760:w=1080:h=5:color=0x38bdf8:t=fill`,
    `drawtext=text='SWIV LAROUZE INFO POU TOUT NOUVEL VERIFYE'${fontArg}:fontcolor=white:fontsize=28:x=(w-text_w)/2:y=1825`
  ].join(',');

  try {
    if (hasVo) {
      execFileSync('ffmpeg', [
        '-y', '-stream_loop', '-1', '-t', '12', '-i', inVideoPath,
        '-i', voMp3,
        '-vf', vf,
        '-map', '0:v:0', '-map', '1:a:0',
        '-t', '12',
        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
        outVideoPath
      ], { stdio: 'ignore' });
    } else {
      execFileSync('ffmpeg', [
        '-y', '-i', inVideoPath, '-t', '25',
        '-vf', vf,
        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '128k',
        outVideoPath
      ], { stdio: 'ignore' });
    }
  } finally {
    if (fs.existsSync(voMp3)) try { fs.unlinkSync(voMp3); } catch (e) {}
  }
}

async function fetchVerifiedPhoto(query, newsData, destPath) {
  if (lastUserMediaFrame && fs.existsSync(lastUserMediaFrame) && (Date.now() - lastUserMediaTime < 90000)) {
    fs.copyFileSync(lastUserMediaFrame, destPath);
    return true;
  }

  // 1. Try the exact article's og:image or twitter:image first (guarantees poster matches post!)
  if (newsData && newsData.articleUrl) {
    try {
      const artRes = await fetch(newsData.articleUrl, { headers: { 'User-Agent': USER_AGENT }, signal: AbortSignal.timeout(6000) });
      if (artRes.ok) {
        const html = await artRes.text();
        const imgMatch = html.match(/property=["']og:image["'][^>]+content=["'](https?:\/\/[^"']+)["']/i)
                      || html.match(/content=["'](https?:\/\/[^"']+)["'][^>]+property=["']og:image["']/i)
                      || html.match(/name=["']twitter:image["'][^>]+content=["'](https?:\/\/[^"']+)["']/i)
                      || html.match(/content=["'](https?:\/\/[^"']+)["'][^>]+name=["']twitter:image["']/i);
        if (imgMatch && imgMatch[1] && !/logo|icon|avatar|flag|birthday|greeting|default|placeholder/i.test(imgMatch[1])) {
          const imgRes = await fetch(decodeHtml(imgMatch[1]), { headers: { 'User-Agent': USER_AGENT }, signal: AbortSignal.timeout(6000) });
          if (imgRes.ok) {
            const buf = Buffer.from(await imgRes.arrayBuffer());
            if (buf.length > 22000) {
              fs.writeFileSync(destPath, buf);
              return true;
            }
          }
        }
      }
    } catch (e) {}
  }

  // 2. Try the exact article's Bing News RSS image (without &c=7 white padding) BEFORE generic wiki fallbacks
  if (newsData && newsData.newsImage) {
    try {
      const rawBingImg = newsData.newsImage.replace(/^http:/, 'https:').replace(/&c=\d+/g, '');
      const imgRes = await fetch(rawBingImg, { headers: { 'User-Agent': USER_AGENT }, signal: AbortSignal.timeout(6000) });
      if (imgRes.ok) {
        const buf = Buffer.from(await imgRes.arrayBuffer());
        if (buf.length > 15000) {
          fs.writeFileSync(destPath, buf);
          return true;
        }
      }
    } catch (e) {}
  }

  // 3. Fallback: Wikimedia Commons search using the ACTUAL article title (not an unrelated hint)
  try {
    const searchSubject = newsData?.rawTitle || query;
    const enQ = await translateText(searchSubject, 'en');
    const cUrl = `https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrsearch=${encodeURIComponent('filetype:bitmap ' + (enQ || searchSubject))}&gsrnamespace=6&gsrlimit=5&prop=imageinfo&iiprop=url&iiurlwidth=1200&format=json`;
    const cRes = await fetch(cUrl, { headers: { 'User-Agent': WIKI_UA }, signal: AbortSignal.timeout(6000) });
    if (cRes.ok) {
      const cData = await cRes.json();
      const pages = cData.query?.pages || {};
      for (const pid of Object.keys(pages)) {
        const thumbUrl = pages[pid]?.imageinfo?.[0]?.thumburl || pages[pid]?.imageinfo?.[0]?.url;
        if (thumbUrl && /\.(jpg|jpeg|png)$/i.test(thumbUrl) && !/flag|map|logo|icon/i.test(thumbUrl)) {
          const imgRes = await fetch(thumbUrl, { headers: { 'User-Agent': WIKI_UA }, signal: AbortSignal.timeout(6000) });
          if (imgRes.ok) {
            const buf = Buffer.from(await imgRes.arrayBuffer());
            if (buf.length > 25000) {
              fs.writeFileSync(destPath, buf);
              return true;
            }
          }
        }
      }
    }
  } catch (e) {}

  // 4. Last resort: Wikipedia pageimage for wikiHint / query
  const wikiCandidates = [newsData?.wikiHint, query].filter(Boolean);
  for (const wTitle of wikiCandidates) {
    for (const lang of ['en', 'fr']) {
      try {
        const wUrl = `https://${lang}.wikipedia.org/w/api.php?action=query&titles=${encodeURIComponent(wTitle)}&prop=pageimages&format=json&pithumbsize=1200`;
        const wRes = await fetch(wUrl, { headers: { 'User-Agent': WIKI_UA }, signal: AbortSignal.timeout(5000) });
        if (wRes.ok) {
          const wData = await wRes.json();
          const pages = wData.query?.pages || {};
          for (const pid of Object.keys(pages)) {
            const src = pages[pid]?.thumbnail?.source;
            if (src && !/flag|logo|coat_of_arms|map/i.test(src)) {
              const imgRes = await fetch(src, { headers: { 'User-Agent': WIKI_UA }, signal: AbortSignal.timeout(6000) });
              if (imgRes.ok) {
                const buf = Buffer.from(await imgRes.arrayBuffer());
                if (buf.length > 18000) {
                  fs.writeFileSync(destPath, buf);
                  return true;
                }
              }
            }
          }
        }
      } catch (e) {}
    }
  }

  return false;
}

function sanitizeNewsSnippet(rawDesc) {
  let s = cleanSourceSuffix(rawDesc || '');
  if (!s) return '';
  // Remove common French/English paywall, login, bookmark, and cookie UI boilerplate
  const junkPatterns = [
    /pour sauvegarder un article[^.!?]*[.!?]?/gi,
    /vous devez vous connecter[^.!?]*[.!?]?/gi,
    /connectez-vous[^.!?]*[.!?]?/gi,
    /abonnez-vous[^.!?]*[.!?]?/gi,
    /créez (un|votre) compte[^.!?]*[.!?]?/gi,
    /déjà abonné[^.!?]*[.!?]?/gi,
    /sign in to[^.!?]*[.!?]?/gi,
    /log in to[^.!?]*[.!?]?/gi,
    /subscribe to[^.!?]*[.!?]?/gi,
    /create a free account[^.!?]*[.!?]?/gi,
    /to save (this|an) article[^.!?]*[.!?]?/gi,
    /continue reading[^.!?]*[.!?]?/gi,
    /read the full (story|article)[^.!?]*[.!?]?/gi
  ];
  for (const rx of junkPatterns) {
    s = s.replace(rx, ' ');
  }
  s = s.replace(/\s+/g, ' ').trim();
  // Remove broken trailing preposition/article before a period (e.g. "détruite par un .")
  s = s.replace(/\b(un|une|des|le|la|les|du|de|d'|au|aux|par|pour|avec|dans|sur|a|an|the|by|for|with|in|on|of|to)\s*\.\s*$/i, '.');
  s = s.replace(/\.\.\.$/, '.').trim();
  return s;
}

async function searchLiveNews(topic, historyList = []) {
  let rawTitle = '';
  let combinedDesc = '';
  let newsImage = '';
  let articleUrl = '';
  let sourceName = 'Laprès Entènasyonal';

  const frTopic = await translateText(topic, 'fr');
  const enTopic = await translateText(topic, 'en');

  for (const q of [topic, frTopic, enTopic]) {
    if (!q) continue;
    for (const mkt of ['fr-FR', 'en-US']) {
      try {
        const bingUrl = `https://www.bing.com/news/search?q=${encodeURIComponent(q)}&mkt=${mkt}&format=rss`;
        const bRes = await fetch(bingUrl, { headers: { 'User-Agent': USER_AGENT }, signal: AbortSignal.timeout(6000) });
        const bXml = await bRes.text();
        const items = [...bXml.matchAll(/<item>([\s\S]*?)<\/item>/g)].map(m => m[1]);

        for (const it of items) {
          const tMatch = it.match(/<title><!\[CDATA\[([\s\S]*?)\]\]><\/title>/) || it.match(/<title>([\s\S]*?)<\/title>/);
          const dMatch = it.match(/<description><!\[CDATA\[([\s\S]*?)\]\]><\/description>/) || it.match(/<description>([\s\S]*?)<\/description>/);
          const imgMatch = it.match(/<News:Image>([\s\S]*?)<\/News:Image>/);
          const srcMatch = it.match(/<News:Source>([\s\S]*?)<\/News:Source>/);
          const urlMatch = it.match(/url=(https?%3a%2f%2f[^&<]+)/i);

          const candTitle = tMatch ? cleanSourceSuffix(tMatch[1]) : '';
          const candUrl = urlMatch ? decodeURIComponent(urlMatch[1]) : '';
          const candDesc = dMatch ? sanitizeNewsSnippet(dMatch[1]) : '';
          if (!candTitle || candTitle.length < 15) continue;
          // Skip items whose description is empty or pure boilerplate after sanitization
          if (!candDesc || candDesc.length < 60) continue;

          // Skip if already in published history!
          if (isAlreadyPublished(candTitle, candUrl, historyList)) continue;

          rawTitle = candTitle;
          articleUrl = candUrl;
          if (imgMatch) newsImage = decodeHtml(imgMatch[1]);
          if (srcMatch) sourceName = decodeHtml(srcMatch[1]);
          combinedDesc = candDesc;
          break;
        }
        if (rawTitle) break;
      } catch (e) {}
    }
    if (rawTitle) break;
  }

  if (!rawTitle) rawTitle = cleanSourceSuffix(topic);
  if (!combinedDesc || combinedDesc.length < 50) {
    combinedDesc = `${rawTitle}.`;
  }

  const creoleTitle = await translateText(rawTitle, 'ht');
  const creoleDesc = await translateText(combinedDesc, 'ht');

  historyList.push(rawTitle);
  if (creoleTitle) historyList.push(creoleTitle);
  if (articleUrl) historyList.push(articleUrl);
  saveHistory(historyList);

  return {
    rawTitle,
    title: creoleTitle || rawTitle,
    desc: creoleDesc || combinedDesc,
    newsImage,
    articleUrl,
    sourceName
  };
}

function buildLarouzePost(topic, newsData, preferUserTitle = false) {
  const cleanTitle = preferUserTitle
    ? polishCreoleTerms(cleanSourceSuffix(topic))
    : polishCreoleTerms(cleanSourceSuffix(newsData.title || topic)).replace(/[«»"]/g, '').trim();
  const { t1, t2 } = splitIntoTwoCleanLines(cleanTitle, 26);

  const tLow = (topic + ' ' + cleanTitle).toLowerCase();
  let badge = "FLASH INFO";
  let badgeColor = "#DC2626";
  let kicker = "AKTYALITE VERIFYE";
  let hookQuestion = "Ki opinyon pa w sou nouvèl sa a? 👇";
  let hashtags = "#LarouzeInfo #Aktyalite #Entènasyonal #Enfo";

  if (tLow.includes('polis') || tLow.includes('pnh') || tLow.includes('gang') || tLow.includes('sekirite') || tLow.includes('operasyon') || tLow.includes('solda') || tLow.includes('fils-aim') || tLow.includes('fadh')) {
    badge = "SEKIRITE & LETA";
    badgeColor = "#DC2626";
    kicker = "PRIMATI • PNH & SEKIRITE";
    hookQuestion = "Èske w panse mezi sekirite sa yo ap bay rezilta sou teren an? 🇭🇹👇";
    hashtags = "#LarouzeInfo #Ayiti #Sekirite #PNH";
  } else if (tLow.includes('nasyonzini') || tLow.includes('onu') || tLow.includes('trump') || tLow.includes('bukele') || tLow.includes('salvador') || tLow.includes('diplomasi') || tLow.includes('g20') || tLow.includes('oea') || tLow.includes('caricom')) {
    badge = "DIPLOMASI MONDYAL";
    badgeColor = "#0284C7";
    kicker = "DIPLOMASI • AYITI & LEMOND";
    hookQuestion = "Ki enpak desizyon diplomatik sa a ka genyen nan mwa k ap vini yo? 🌍👇";
    hashtags = "#LarouzeInfo #Diplomasi #Entènasyonal #Ayiti";
  } else if (tLow.includes('webb') || tLow.includes('nasa') || tLow.includes('lespas') || tLow.includes('syans') || tLow.includes('galaksi') || tLow.includes('voyager') || tLow.includes('esa') || tLow.includes('hubble')) {
    badge = "SYANS & LESPAS";
    badgeColor = "#7C3AED";
    kicker = "NASA & ESA • DEKOUVÈT SYANTIFIK";
    hookQuestion = "Ki sa dekouvèt syantifik sa a aprann nou sou linivè a? 🔭👇";
    hashtags = "#LarouzeInfo #Syans #Lespas #Dekouvèt";
  } else if (tLow.includes('ekonomi') || tLow.includes('brh') || tLow.includes('bank mondyal') || tLow.includes('dyaspora') || tLow.includes('agrikilti') || tLow.includes('bid') || tLow.includes('fmi') || tLow.includes('ladwàn')) {
    badge = "EKONOMI & DYASPORA";
    badgeColor = "#D97706";
    kicker = "EKONOMI • FINANS & DYASPORA";
    hookQuestion = "Kijan desizyon ekonomik sa a ap afekte lavi chak jou fanmi yo? 💵👇";
    hashtags = "#LarouzeInfo #Ekonomi #Ayiti #DyasporaAyisyen";
  } else if (tLow.includes('tps') || tLow.includes('imigrasyon') || tLow.includes('depòtasyon') || tLow.includes('sante') || tLow.includes('oms') || tLow.includes('lopital') || tLow.includes('dwa moun') || tLow.includes('unicef') || tLow.includes('imanitè')) {
    badge = "SOSYETE & DYASPORA";
    badgeColor = "#0284C7";
    kicker = "DYASPORA • SANTE & IMANITÈ";
    hookQuestion = "Ki aksyon ijan otorite yo dwe pran pou sipòte fanmi ki pi vilnerab yo? 👇";
    hashtags = "#LarouzeInfo #Sosyete #Imanitè #DyasporaAyisyen";
  }

  let bodyFacts = polishCreoleTerms(decodeHtml(newsData.desc || '')).replace(/\s+/g, ' ').trim();
  const srcLabel = newsData.sourceName ? ` (Sous : ${newsData.sourceName})` : '';

  const postText =
`${hookQuestion}

${cleanTitle}.

${bodyFacts}${srcLabel}

${hashtags}`;

  const posterSummary = bodyFacts.length > 15
    ? bodyFacts.split(/(?<=[.!?])\s+/)[0].slice(0, 155)
    : `${cleanTitle} • Sous: ${newsData.sourceName || 'Verifye'}`;

  return {
    badge,
    badgeColor,
    kicker,
    t1,
    t2,
    sum1: posterSummary,
    postText
  };
}

async function processTopic(chatId, clean, historyList = null, wikiHint = '') {
  const hist = historyList || loadHistory();
  lastUserTextTopic = clean;
  lastUserTextTime = Date.now();

  try {
    const newsData = await searchLiveNews(clean, hist);
    if (wikiHint) newsData.wikiHint = wikiHint;
    const preferUserTitle = clean.split(' ').length >= 6 && !wikiHint;
    const meta = buildLarouzePost(clean, newsData, preferUserTitle);
    const ts = Date.now();
    const rawImg = path.join(WORK_DIR, `raw_${ts}.jpg`);
    const outImg = path.join(WORK_DIR, `poster_${ts}.jpg`);

    await fetchVerifiedPhoto(clean, newsData, rawImg);
    renderCloudPoster(rawImg, outImg, meta);
    await sendPhotoAndPost(chatId, outImg, `✅ AFISH + POST LAROUZE INFO PARE : ${meta.t1} ${meta.t2}`, meta.postText);
  } catch (e) {
    await sendText(chatId, `⚠️ Erè: ${e.message}`);
  }
}

// Rotating pool of 5 categories x 8 dynamic search topics + Wiki Portrait hints so EVERY hourly batch finds fresh, distinct news
const ROTATING_POOLS = [
  // Pool 1: Haiti Security & Governance
  [
    { q: "Alix Didier Fils-Aimé Primature Haïti sécurité PNH", wiki: "Alix Didier Fils-Aimé" },
    { q: "Police Nationale d'Haïti PNH opération anti-gang Port-au-Prince", wiki: "National Police of Haiti" },
    { q: "Forces Armées d'Haïti FAd'H Mario Andrésol défense sécurité", wiki: "Armed Forces of Haiti" },
    { q: "Mission sécurité Haïti Salvador soldats contingent PNH", wiki: "Nayib Bukele" },
    { q: "Conseil Électoral Provisoire Haïti élections sécurité", wiki: "Port-au-Prince" }
  ],
  // Pool 2: World Diplomacy & International Affairs
  [
    { q: "ONU Conseil de sécurité résolution Haïti António Guterres", wiki: "António Guterres" },
    { q: "OEA Albert Ramdin Haïti diplomatie Amériques", wiki: "Albert Ramdin" },
    { q: "CARICOM Haïti sommet chefs d'État Caraïbes", wiki: "Mia Mottley" },
    { q: "Union Européenne diplomatie sommet Bruxelles aide internationale", wiki: "António Costa" },
    { q: "Sommet G20 Miami diplomatie mondiale économie", wiki: "Donald Trump" }
  ],
  // Pool 3: Space & Science Discoveries
  [
    { q: "NASA Voyager 1 interstellar space discovery", wiki: "Voyager 1" },
    { q: "ESA Hera asteroid Dimorphos mission space", wiki: "Hera (spacecraft)" },
    { q: "NASA Hubble Space Telescope galaxy discovery", wiki: "Hubble Space Telescope" },
    { q: "ESA Euclid space telescope quasar dark universe", wiki: "Euclid (spacecraft)" },
    { q: "BepiColombo Mercury orbit ESA JAXA discovery", wiki: "BepiColombo" }
  ],
  // Pool 4: Haiti Economy, Diaspora & Development
  [
    { q: "Banque Mondiale Haïti économie diaspora transferts", wiki: "Economy of Haiti" },
    { q: "Banque de la République d'Haïti BRH gourde inflation", wiki: "Bank of the Republic of Haiti" },
    { q: "Banque Interaméricaine de Développement BID Haïti programme social", wiki: "Inter-American Development Bank" },
    { q: "Fonds Monétaire International FMI Haïti économie budget", wiki: "International Monetary Fund" },
    { q: "Agriculture Haïti sécurité alimentaire PAM FAO", wiki: "Cap-Haïtien" }
  ],
  // Pool 5: Diaspora, Immigration, Health & Humanitarian Affairs (ZERO SPORT)
  [
    { q: "Diaspora haïtienne TPS immigration États-Unis Cap-Haïtien", wiki: "Cap-Haïtien" },
    { q: "Organisation Mondiale de la Santé OMS Haïti hôpital aide médicale", wiki: "Tedros Adhanom Ghebreyesus" },
    { q: "UNESCO patrimoine éducation culture Haïti Citadelle", wiki: "Citadelle Laferrière" },
    { q: "OCHA UNICEF aide humanitaire Haïti enfants familles", wiki: "Catherine Russell" },
    { q: "Aéroport International Toussaint Louverture Haïti vols commerciaux", wiki: "Toussaint Louverture International Airport" }
  ]
];

async function syncHistoryToGitHub() {
  const ghToken = process.env.GH_PAT;
  if (!ghToken || !fs.existsSync(HISTORY_PATH)) return;
  const owner = 'gaelledorvil6-ship-it';
  const repo = 'larouze-info';
  try {
    let sha = undefined;
    const check = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/cloud/published_history.json`, {
      headers: { 'User-Agent': 'Larouze-Bot', 'Authorization': `token ${ghToken}` },
      signal: AbortSignal.timeout(10000)
    });
    if (check.status === 200) {
      const ex = await check.json();
      sha = ex.sha;
    }
    const payload = fs.readFileSync(HISTORY_PATH).toString('base64');
    await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/cloud/published_history.json`, {
      method: 'PUT',
      headers: {
        'User-Agent': 'Larouze-Bot',
        'Authorization': `token ${ghToken}`,
        'Accept': 'application/vnd.github.v3+json',
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        message: 'Update Cloud published_history.json for zero repetition',
        content: payload,
        sha
      }),
      signal: AbortSignal.timeout(10000)
    });
  } catch (e) {}
}

async function runHourlyBatch(chatId = DEFAULT_CHAT_ID) {
  const hist = loadHistory();
  const hourSeed = Math.floor(Date.now() / (3600 * 1000));
  for (let catIdx = 0; catIdx < ROTATING_POOLS.length; catIdx++) {
    const pool = ROTATING_POOLS[catIdx];
    const pick = pool[(hourSeed + catIdx) % pool.length];
    await processTopic(chatId, pick.q, hist, pick.wiki);
  }
  await syncHistoryToGitHub();
}

async function handleVideoMessage(chatId, msg) {
  const videoObj = msg.video || msg.animation || msg.document;
  if (!videoObj || !videoObj.file_id) return;

  const caption = (msg.caption || '').trim() || ((Date.now() - lastUserTextTime < 300000) ? lastUserTextTopic : '');
  const topicText = caption || 'NOUVÈL CHO SOU TEREN AN';

  await sendText(chatId, `🎬 Mwen resevwa videyo w la! M ap monte REEL 9:16 Larouze INFO a ak vwa Kreyòl ElevenLabs (Wesly) + tèks pòs la pou: "${topicText}"...`);

  try {
    const fileRes = await fetch(`${API_BASE}/getFile?file_id=${videoObj.file_id}`);
    const fileInfo = await fileRes.json();
    if (!fileInfo.ok) {
      await sendText(chatId, `⚠️ Telegram pa t ka telechaje videyo a (fichye a ka depase 20MB).`);
      return;
    }

    const ts = Date.now();
    const rawVideo = path.join(WORK_DIR, `vraw_${ts}.mp4`);
    const outReel = path.join(WORK_DIR, `vreel_${ts}.mp4`);

    const dlRes = await fetch(`${FILE_BASE}/${fileInfo.result.file_path}`);
    const buf = Buffer.from(await dlRes.arrayBuffer());
    fs.writeFileSync(rawVideo, buf);

    const newsData = caption ? await searchLiveNews(caption, loadHistory()) : {
      title: topicText,
      desc: `Gade videyo sa a ki fenk tonbe sou teren an konsènan ${topicText}. Imaj sa yo ap fè gwo bri kounye a sou rezo sosyal yo pandan tout moun ap swiv evolisyon sitiyasyon an.`,
      sourceName: 'Videyo sou Teren an'
    };

    const meta = buildLarouzePost(topicText, newsData, Boolean(caption));

    await renderBrandedVideoReel(rawVideo, outReel, meta);
    if (fs.existsSync(outReel)) {
      await sendVideoReel(chatId, outReel, `🎙️🎬 REEL LAROUZE INFO AK VWA ELEVENLABS : ${meta.t1} ${meta.t2}`);
      await sendText(chatId, meta.postText);
    }
  } catch (err) {
    await sendText(chatId, `⚠️ Erè videyo: ${err.message}`);
  }
}

async function handlePhotoMessage(chatId, msg) {
  const photo = msg.photo[msg.photo.length - 1];
  const caption = (msg.caption || '').trim() || ((Date.now() - lastUserTextTime < 300000) ? lastUserTextTopic : 'NOUVÈL CHO AYITI');
  await sendText(chatId, "🎨 M ap transfòme foto w la an Afish Modèl A + Post Kreyòl Larouze INFO...");

  const fileRes = await fetch(`${API_BASE}/getFile?file_id=${photo.file_id}`);
  const fileInfo = await fileRes.json();
  if (!fileInfo.ok) return;

  const ts = Date.now();
  const rawImg = path.join(WORK_DIR, `uimg_${ts}.jpg`);
  const outImg = path.join(WORK_DIR, `uposter_${ts}.jpg`);

  const dlRes = await fetch(`${FILE_BASE}/${fileInfo.result.file_path}`);
  const buf = Buffer.from(await dlRes.arrayBuffer());
  fs.writeFileSync(rawImg, buf);

  lastUserMediaFrame = rawImg;
  lastUserMediaTime = Date.now();

  const newsData = await searchLiveNews(caption, loadHistory());
  const meta = buildLarouzePost(caption, newsData, Boolean(msg.caption));
  renderCloudPoster(rawImg, outImg, meta);
  await sendPhotoAndPost(chatId, outImg, `✅ AFISH AK POST OU A PARE !`, meta.postText);
}

async function triggerNextCloudCycle() {
  const ghToken = process.env.GH_PAT;
  if (!ghToken) return;
  const owner = 'gaelledorvil6-ship-it';
  const repo = 'larouze-info';
  try {
    let sha = undefined;
    const check = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/cloud/heartbeat.json`, {
      headers: { 'User-Agent': 'Larouze-Bot', 'Authorization': `token ${ghToken}` },
      signal: AbortSignal.timeout(10000)
    });
    if (check.status === 200) {
      const ex = await check.json();
      sha = ex.sha;
    }
    const payload = Buffer.from(JSON.stringify({ lastCycleEnd: new Date().toISOString() }, null, 2)).toString('base64');
    await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/cloud/heartbeat.json`, {
      method: 'PUT',
      headers: {
        'User-Agent': 'Larouze-Bot',
        'Authorization': `token ${ghToken}`,
        'Accept': 'application/vnd.github.v3+json',
        'Content-Type': 'application/json'
      },
      body: JSON.stringify({
        message: 'Cloud 24/7 auto-heartbeat relay',
        content: payload,
        sha
      }),
      signal: AbortSignal.timeout(10000)
    });
  } catch (e) {}
}

async function main() {
  let lastHourlyTime = Date.now();
  if (process.env.RUN_HOURLY === 'true') {
    await runHourlyBatch();
  }

  const endTime = Date.now() + 290 * 60 * 1000;
  let offset = 0;
  try {
    const initRes = await fetch(`${API_BASE}/getUpdates?offset=-1`, { signal: AbortSignal.timeout(10000) });
    const initData = await initRes.json();
    if (initData.ok && initData.result.length > 0) {
      offset = initData.result[initData.result.length - 1].update_id + 1;
    }
  } catch (e) {}

  console.log("Larouze Cloud 24/7 Engine v8 (Model A Pillow + Dynamic Rotating Pools + History Deduplication + ElevenLabs) active...");
  while (Date.now() < endTime) {
    try {
      if (process.env.RUN_HOURLY === 'true' && (Date.now() - lastHourlyTime >= 60 * 60 * 1000)) {
        lastHourlyTime = Date.now();
        await runHourlyBatch();
      }

      const res = await fetch(`${API_BASE}/getUpdates?offset=${offset}&timeout=15`, {
        signal: AbortSignal.timeout(22000)
      });
      const data = await res.json();
      if (data.ok && data.result.length > 0) {
        for (const upd of data.result) {
          offset = upd.update_id + 1;
          const msg = upd.message;
          if (!msg) continue;
          const chatId = String(msg.chat.id);
          if (msg.video || msg.animation || (msg.document && msg.document.mime_type && msg.document.mime_type.startsWith('video/'))) {
            await handleVideoMessage(chatId, msg);
          } else if (msg.photo && msg.photo.length > 0) {
            await handlePhotoMessage(chatId, msg);
          } else if (msg.text) {
            const clean = msg.text.trim();
            if (clean === '/5' || clean === '/post' || clean.toLowerCase().includes('voye 5') || clean.toLowerCase().includes('5 post')) {
              await runHourlyBatch(chatId);
            } else if (clean.toLowerCase().includes('studio mobil')) {
              await sendText(chatId, "📱 *STUDIO MOBIL LAROUZE INFO*\n👉 https://gaelledorvil6-ship-it.github.io/larouze-info/");
            } else {
              await processTopic(chatId, clean);
            }
          }
        }
      }
    } catch (e) {
      await new Promise(r => setTimeout(r, 3000));
    }
  }

  await triggerNextCloudCycle();
  process.exit(0);
}

main();
