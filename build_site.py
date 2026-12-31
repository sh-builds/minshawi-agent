import os
import sys
import json
import html
import time
import shutil
import subprocess
from datetime import datetime
from urllib.parse import quote
from PIL import Image, ImageDraw
import daily_agent

try:
    sys.stdout.reconfigure(line_buffering=True)
except Exception:
    pass

DOCS_DIR = "docs"
VIDEOS_WEB_DIR = os.path.join(DOCS_DIR, "videos")
SHORT_NAMES = {
    "minshawi": "المنشاوي",
    "abdulbasit": "عبد الباسط",
    "husary": "الحصري",
    "dosari": "الدوسري",
    "qatami": "القطامي",
    "alafasy": "العفاسي",
    "muaiqly": "المعيقلي",
    "ghamdi": "الغامدي",
    "shuraim": "الشريم",
    "sudais": "السديس",
    "ayyoub": "محمد أيوب",
    "hudhaify": "الحذيفي",
    "abbad": "فارس عباد",
    "ajmi": "العجمي",
    "basfar": "بصفر",
}


def build_pwa_assets():
    os.makedirs(DOCS_DIR, exist_ok=True)
    size, ink, gold = 512, (7, 19, 31, 255), (224, 184, 102, 255)
    img = Image.new("RGBA", (size, size), ink)
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([24, 24, size - 24, size - 24], radius=110, fill=gold)
    draw.rounded_rectangle([38, 38, size - 38, size - 38], radius=98, fill=ink)
    cx, cy = size // 2, size // 2 - 15
    draw.ellipse([cx - 125, cy - 125, cx + 125, cy + 125], fill=gold)
    draw.ellipse([cx - 88, cy - 142, cx + 142, cy + 88], fill=ink)
    points = [(68, -45), (80, -18), (108, -18), (85, 0), (94, 28), (68, 12), (42, 28), (51, 0), (28, -18), (56, -18)]
    draw.polygon([(cx + x, cy + y) for x, y in points], fill=gold)
    img.save(os.path.join(DOCS_DIR, "icon.png"))

    manifest = {
        "name": "روائع التلاوات الخاشعة",
        "short_name": "تلاوات خاشعة",
        "start_url": "./",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#07131f",
        "theme_color": "#07131f",
        "icons": [{"src": "icon.png", "sizes": "512x512", "type": "image/png", "purpose": "any maskable"}],
    }
    with open(os.path.join(DOCS_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)


def prepare_media(item):
    """ينسخ الفيديو وملف الصوت MP3 إلى مجلد الويب ويولّد صورة غلاف واضحة."""
    src_video = item["file_path"]
    base_name = os.path.splitext(os.path.basename(src_video))[0]
    dst_video = os.path.join(VIDEOS_WEB_DIR, f"{base_name}.mp4")
    shutil.copy2(src_video, dst_video)

    ffmpeg = shutil.which("ffmpeg")
    src_audio = item.get("audio_path") or os.path.splitext(src_video)[0] + ".mp3"
    dst_audio = os.path.join(VIDEOS_WEB_DIR, f"{base_name}.mp3")
    audio_file = None

    if os.path.exists(src_audio):
        shutil.copy2(src_audio, dst_audio)
        audio_file = f"{base_name}.mp3"
    elif ffmpeg:
        subprocess.run([
            ffmpeg, "-y", "-loglevel", "error",
            "-i", dst_video, "-vn", "-c:a", "libmp3lame", "-b:a", "192k", dst_audio
        ])
        if os.path.exists(dst_audio):
            audio_file = f"{base_name}.mp3"

    poster_file = None
    if ffmpeg:
        poster = f"{base_name}.jpg"
        poster_path = os.path.join(VIDEOS_WEB_DIR, poster)
        subprocess.run([
            ffmpeg, "-y", "-loglevel", "error",
            "-ss", "2", "-i", dst_video, "-frames:v", "1",
            "-vf", "scale=540:-2", "-q:v", "4", poster_path
        ])
        if os.path.exists(poster_path):
            poster_file = poster

    return poster_file, audio_file


PAGE = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#07131f">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="تلاوات خاشعة">
<link rel="manifest" href="manifest.json">
<link rel="apple-touch-icon" href="icon.png">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Aref+Ruqaa:wght@700&family=Cairo:wght@400;700&display=swap">
<title>روائع التلاوات الخاشعة - __DATE__</title>
<style>
:root{color-scheme:dark;--ink:#07131f;--panel:#0d2032;--line:rgba(224,184,102,.22);--gold:#e0b866;--text:#f4eee0;--muted:#a3b4c6;--teal:#3cc9a9;
--star:polygon(50% 0,65% 15%,85% 15%,85% 35%,100% 50%,85% 65%,85% 85%,65% 85%,50% 100%,35% 85%,15% 85%,15% 65%,0 50%,15% 35%,15% 15%,35% 15%)}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;min-height:100vh;color:var(--text);font-family:Cairo,system-ui,sans-serif;background:radial-gradient(90% 420px at 50% 0,#163b5c,transparent) no-repeat,var(--ink)}
main{max-width:1080px;margin:auto;padding:calc(20px + env(safe-area-inset-top)) 14px calc(90px + env(safe-area-inset-bottom))}
header{display:flex;align-items:center;justify-content:space-between;gap:14px;padding-bottom:12px}
h1{margin:0;font:700 clamp(1.8rem,8vw,3rem)/1.5 'Aref Ruqaa',serif;color:var(--gold)}
header p{margin:0;color:var(--muted);font-size:.85rem}
.seal{--p:0;flex:none;width:92px;aspect-ratio:1;display:grid;place-items:center;clip-path:var(--star);background:conic-gradient(var(--teal) calc(var(--p)*1%),var(--gold) 0)}
.seal span{width:84%;aspect-ratio:1;display:grid;place-content:center;text-align:center;line-height:1.1;clip-path:var(--star);background:var(--ink)}
.seal b{font-size:1.5rem}.seal small{font-size:.7rem;color:var(--muted)}
.warn{display:flex;align-items:center;gap:10px;padding:12px 16px;margin-bottom:14px;border-radius:14px;background:rgba(220,38,38,.16);border:1.5px solid #ef4444;color:#fecaca;font-size:.92rem;line-height:1.6}
.warn svg{flex:none;width:22px;height:22px;color:#f87171}
.warn b{color:#fff}
nav{position:sticky;top:env(safe-area-inset-top,0px);z-index:5;display:flex;gap:8px;overflow-x:auto;padding:10px 2px;margin-bottom:12px;background:var(--ink);scrollbar-width:none}
.list{display:grid;gap:20px;align-items:start;grid-template-columns:repeat(auto-fill,minmax(min(100%,320px),1fr))}
.card{padding:12px;border-radius:24px;background:var(--panel);border:1px solid var(--line)}
.card.active{border-color:var(--gold)}
.card.done{border-color:var(--teal)}
.head{display:flex;align-items:center;gap:12px;margin-bottom:10px}
.num{flex:none;width:44px;aspect-ratio:1;display:grid;place-items:center;clip-path:var(--star);background:var(--gold);color:var(--ink);font-weight:700}
h2{margin:0;font:700 1.4rem/1.5 'Aref Ruqaa',serif}
.meta{display:flex;flex-wrap:wrap;column-gap:12px;font-size:.78rem;color:var(--muted)}
video{display:block;width:100%;aspect-ratio:9/16;max-height:68vh;object-fit:contain;background:#000;border-radius:12px}
summary{cursor:pointer;padding:11px 4px;font-size:.85rem;color:var(--muted)}
.cap{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.86rem;line-height:1.7;padding:0 4px 12px}
.btns{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}
button,.btn{display:flex;align-items:center;justify-content:center;gap:6px;min-height:46px;padding:4px 8px;border-radius:12px;border:1px solid var(--line);background:transparent;color:var(--text);font:700 .82rem Cairo,system-ui,sans-serif;text-decoration:none;cursor:pointer}
button:hover,.btn:hover{border-color:var(--gold)}
button:active,.btn:active{transform:scale(.98)}
button:disabled{opacity:.6;cursor:wait}
:focus-visible{outline:3px solid var(--teal);outline-offset:2px}
.share{grid-column:1/-1;min-height:54px;font-size:1rem;background:var(--gold);color:var(--ink)}
.mp3{border-color:rgba(224,184,102,.42);color:var(--gold);background:rgba(224,184,102,.08)}
.mp3 svg{flex:none;width:17px;height:17px}
nav button{flex:none;min-height:44px;padding-inline:16px;border-radius:99px}
nav button[aria-pressed=true]{background:var(--gold);color:var(--ink)}
.done .mark{background:var(--teal);color:var(--ink)}
#toast{position:fixed;inset-inline:16px;bottom:calc(16px + env(safe-area-inset-bottom));max-width:420px;margin:auto;padding:12px 16px;border-radius:12px;background:var(--text);color:var(--ink);text-align:center;font-weight:700;opacity:0;transform:translateY(12px);transition:opacity .2s,transform .2s;pointer-events:none;z-index:9}
#toast.show{opacity:1;transform:none}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
</style>
</head>
<body>
<main>
<header>
  <div><h1>روائع التلاوات الخاشعة</h1><p>دفعة __DATE__</p></div>
  <div class="seal" id="seal" role="status" aria-label="عدد المقاطع المنشورة"><span><b id="count">0</b><small>من __COUNT__</small></span></div>
</header>
<div class="warn" role="note">
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>
  <span><b>تنبيه قبل النشر:</b> يرجى مشاهدة الفيديو كاملاً والتأكد من سلامة التلاوة والتفسير قبل مشاركته مع الناس.</span>
</div>
<nav aria-label="تصفية حسب القارئ">__TABS__</nav>
<div class="list" id="list">__CARDS__</div>
</main>
<div id="toast" role="status"></div>
<script>
const KEY = 'done-__VER__', LABEL = 'مشاركة ونشر';
const cards = [...document.querySelectorAll('.card')], files = new Map();
let done = new Set(), timer;
try {
  Object.keys(localStorage).forEach(k => {
    if (k.startsWith('done-') && k !== KEY) localStorage.removeItem(k);
  });
  done = new Set(JSON.parse(localStorage.getItem(KEY) || '[]'));
} catch {}

function paint() {
  cards.forEach(c => {
    const d = done.has(c.dataset.name), b = c.querySelector('.mark');
    c.classList.toggle('done', d);
    b.textContent = d ? '✓ منشور' : 'علّمه منشور';
    b.setAttribute('aria-pressed', d);
  });
  const n = cards.filter(c => done.has(c.dataset.name)).length;
  document.getElementById('count').textContent = n;
  document.getElementById('seal').style.setProperty('--p', cards.length ? n / cards.length * 100 : 0);
}
function setDone(c, value) {
  value ? done.add(c.dataset.name) : done.delete(c.dataset.name);
  try { localStorage.setItem(KEY, JSON.stringify([...done])); } catch {}
  paint();
}
function toast(msg) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.classList.add('show');
  clearTimeout(timer);
  timer = setTimeout(() => el.classList.remove('show'), 3000);
}
async function copy(text) {
  try { await navigator.clipboard.writeText(text); return true; }
  catch {
    const t = document.createElement('textarea');
    t.value = text; document.body.append(t); t.select();
    const ok = document.execCommand('copy'); t.remove(); return ok;
  }
}
async function share(card, btn) {
  const text = card.querySelector('.cap').textContent, name = card.dataset.name;
  copy(text);
  try {
    let file = files.get(name);
    if (!file) {
      btn.disabled = true;
      btn.textContent = 'عم نجهّز الفيديو…';
      const res = await fetch(card.dataset.url);
      if (!res.ok) throw new Error(res.status);
      file = new File([await res.blob()], name, { type: 'video/mp4' });
      files.set(name, file);
    }
    if (navigator.canShare && navigator.canShare({ files: [file] })) {
      await navigator.share({ files: [file], text });
      setDone(card, true);
      toast('الوصف منسوخ، الصقه عند النشر');
    } else {
      card.querySelector('a[download]').click();
      toast('الوصف منسوخ والفيديو عم ينزل');
    }
    btn.textContent = LABEL;
  } catch (err) {
    if (err.name === 'NotAllowedError' && files.has(name)) {
      btn.textContent = 'الفيديو جاهز، اضغط مرة ثانية';
    } else {
      btn.textContent = LABEL;
      if (err.name !== 'AbortError') toast('ما زبطت المشاركة، جرّب زر الحفظ');
    }
  } finally {
    btn.disabled = false;
  }
}

document.getElementById('list').addEventListener('click', e => {
  const btn = e.target.closest('[data-act]');
  if (!btn) return;
  const card = btn.closest('.card'), act = btn.dataset.act;
  if (act === 'share') share(card, btn);
  if (act === 'mark') setDone(card, !done.has(card.dataset.name));
  if (act === 'copy') copy(card.querySelector('.cap').textContent)
    .then(ok => toast(ok ? 'تم نسخ الوصف' : 'ما انتسخ، انسخه يدوياً'));
});
document.querySelector('nav').addEventListener('click', e => {
  const tab = e.target.closest('button');
  if (!tab) return;
  document.querySelectorAll('nav button').forEach(b => b.setAttribute('aria-pressed', b === tab));
  cards.forEach(c => {
    c.hidden = tab.dataset.r !== 'all' && c.dataset.reciter !== tab.dataset.r;
    if (c.hidden) c.querySelector('video').pause();
  });
});
document.addEventListener('play', e => {
  cards.forEach(c => {
    const v = c.querySelector('video');
    if (v !== e.target) v.pause();
    c.classList.toggle('active', v === e.target);
  });
}, true);
paint();
</script>
</body>
</html>"""

MP3_ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>'


def generate_html(batch_items):
    version = str(int(time.time()))
    cards, reciters = [], {}

    for idx, item in enumerate(batch_items, start=1):
        name = os.path.basename(item["file_path"])
        url = f"videos/{quote(name)}?v={version}"
        rid = item.get("reciter_id", "minshawi")
        reciter = item.get("reciter_name", "الشيخ محمد صديق المنشاوي")
        short_label = item.get("reciter_short") or SHORT_NAMES.get(rid, reciter)
        reciters.setdefault(rid, [short_label, 0])[1] += 1

        if item.get("poster"):
            video = f'src="{url}" poster="videos/{quote(item["poster"])}?v={version}" preload="none"'
        else:
            video = f'src="{url}#t=0.5" preload="metadata"'

        mp3_btn = ""
        if item.get("audio_web"):
            mp3_name = item["audio_web"]
            mp3_url = f"videos/{quote(mp3_name)}?v={version}"
            mp3_btn = f'<a class="btn mp3" href="{mp3_url}" download="{html.escape(mp3_name)}" title="تحميل الصوت MP3">{MP3_ICON}<span>حفظ MP3</span></a>'

        cards.append(f"""
<article class="card" data-reciter="{html.escape(rid)}" data-name="{html.escape(name)}" data-url="{url}">
  <div class="head">
    <span class="num">{idx}</span>
    <div>
      <h2>{html.escape(item["surah_name"])}</h2>
      <div class="meta"><span>{html.escape(reciter)}</span><span>{html.escape(item["ayah_range"])}</span><span>{html.escape(item["style"])}</span><span>{item["duration"]} ث</span></div>
    </div>
  </div>
  <video controls playsinline {video}></video>
  <details><summary>وصف المنشور</summary><div class="cap">{html.escape(item["caption"])}</div></details>
  <div class="btns">
    <button class="share" data-act="share">مشاركة ونشر</button>
    <a class="btn" href="{url}" download="{html.escape(name)}">حفظ الفيديو</a>
    {mp3_btn}
    <button data-act="copy">نسخ الوصف</button>
    <button class="mark" data-act="mark">علّمه منشور</button>
  </div>
</article>""")

    tabs = f'<button data-r="all" aria-pressed="true">الكل ({len(batch_items)})</button>'
    tabs += "".join(
        f'<button data-r="{html.escape(rid)}" aria-pressed="false">{html.escape(label)} ({count})</button>'
        for rid, (label, count) in reciters.items()
    )

    page = (PAGE.replace("__DATE__", datetime.now().strftime("%Y-%m-%d"))
                .replace("__COUNT__", str(len(batch_items)))
                .replace("__VER__", version)
                .replace("__TABS__", tabs)
                .replace("__CARDS__", "".join(cards) or "<p>ما في مقاطع اليوم، شغّل السكربت مرة ثانية.</p>"))

    os.makedirs(DOCS_DIR, exist_ok=True)
    with open(os.path.join(DOCS_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


def main():
    daily_agent.run_daily_batch()

    if not os.path.exists(daily_agent.BATCH_FILE):
        raise RuntimeError("لم يتم العثور على pending_batch.json بعد التشغيل.")

    with open(daily_agent.BATCH_FILE, "r", encoding="utf-8") as f:
        batch = json.load(f)

    shutil.rmtree(VIDEOS_WEB_DIR, ignore_errors=True)
    os.makedirs(VIDEOS_WEB_DIR, exist_ok=True)

    for item in batch:
        item["poster"], item["audio_web"] = prepare_media(item)

    build_pwa_assets()
    generate_html(batch)
    print(f"🌐 تم بناء التطبيق وتحديث القائمة مع الصوتيات MP3 لـ {len(batch)} قراء بنجاح!")


if __name__ == "__main__":
    main()
