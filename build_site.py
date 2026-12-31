import os
import re
import html
import json
import time
import shutil
from datetime import datetime
from urllib.parse import quote

DOCS_DIR = "docs"
SHORT_NAMES = {
    "minshawi": "المنشاوي", "abdulbasit": "عبد الباسط", "husary": "الحصري",
    "dosari": "الدوسري", "qatami": "القطامي", "alafasy": "العفاسي",
    "muaiqly": "المعيقلي", "ghamdi": "الغامدي", "shuraim": "الشريم",
    "sudais": "السديس", "ayyoub": "محمد أيوب", "hudhaify": "الحذيفي",
    "abbad": "فارس عباد", "ajmi": "العجمي", "basfar": "بصفر",
}
MP3_ICON = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>'

PAGE = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#0b1724">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="تلاوات خاشعة">
<link rel="manifest" href="manifest.json">
<link rel="apple-touch-icon" href="icon.png">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Amiri:wght@700&family=Aref+Ruqaa:wght@700&family=Cairo:wght@400;600;700&display=swap">
<title>روائع التلاوات الخاشعة - __DATE__</title>
<style>
:root{color-scheme:dark;--bg:#0b1724;--bar:#09121c;--card:#101f2f;--line:rgba(255,255,255,.1);--gold:#eab338;--gold-soft:rgba(234,179,56,.28);--text:#f3f4f6;--muted:#94a3b8;--teal:#3cc9a9}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;min-height:100vh;color:var(--text);font-family:Cairo,system-ui,sans-serif;line-height:1.55;background:radial-gradient(90% 420px at 50% 0,#173452,transparent) no-repeat,var(--bg)}
main{max-width:1380px;margin:auto;padding:calc(18px + env(safe-area-inset-top)) 18px calc(80px + env(safe-area-inset-bottom))}
header{display:flex;justify-content:space-between;align-items:center;gap:16px;padding:4px 4px 14px}
.title-box{text-align:right}
h1{margin:0;font:700 clamp(1.7rem,4.5vw,2.65rem)/1.35 'Aref Ruqaa','Amiri',serif;color:var(--gold)}
.batch-date{margin:2px 0 0;font-size:.9rem;color:var(--muted)}
.star-counter{position:relative;width:78px;height:78px;flex:none;display:grid;place-items:center;text-align:center}
.star-counter svg{position:absolute;inset:0;width:100%;height:100%}
.star-counter .inner{position:relative;z-index:1;line-height:1.1}
.star-counter b{display:block;font-size:1.25rem;color:#fff}
.star-counter span{display:block;font-size:.72rem;color:var(--muted)}
nav{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:10px 14px;margin-bottom:18px;border-radius:16px;background:var(--bar);border:1px solid var(--line)}
nav button{min-height:38px;padding:4px 16px;border-radius:999px;border:1px solid rgba(255,255,255,.12);background:#132334;color:var(--text);font:700 .84rem Cairo,system-ui,sans-serif;cursor:pointer;transition:border-color .2s,background .2s}
nav button:hover{border-color:var(--gold)}
nav button[aria-pressed=true]{background:var(--gold);border-color:var(--gold);color:#0b1724}
.list{display:grid;gap:18px;align-items:start;grid-template-columns:repeat(3,minmax(0,1fr))}
@media(max-width:1024px){.list{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:680px){.list{grid-template-columns:1fr}}
.card{padding:14px;border-radius:18px;background:var(--card);border:1px solid var(--line);box-shadow:0 10px 28px rgba(0,0,0,.35);transition:border-color .2s}
.card:first-child,.card.active{border-color:var(--gold)}
.card.done{order:1;border-color:var(--teal)}
.done video{opacity:.48}
.card-head{display:flex;align-items:center;gap:12px;margin-bottom:12px}
.num-star{position:relative;width:38px;height:38px;flex:none;display:grid;place-items:center}
.num-star svg{position:absolute;inset:0;width:100%;height:100%}
.num-star span{position:relative;z-index:1;font:700 .88rem Cairo,sans-serif;color:#0b1724}
.head-info{flex:1;text-align:center;min-width:0}
h2{margin:0;font:700 1.35rem/1.45 'Aref Ruqaa','Amiri',serif;color:#fff}
.done h2::after{content:' ✓';font:700 .85rem Cairo,sans-serif;color:var(--teal)}
.meta-line{font-size:.82rem;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
video{display:block;width:100%;aspect-ratio:9/16;background:#000;border-radius:12px}
summary{cursor:pointer;padding:9px 4px;font-size:.85rem;color:var(--muted)}
.cap{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.86rem;line-height:1.75;padding:0 4px 10px;color:#e2e8f0}
.btns{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:6px}
button,.btn{display:flex;align-items:center;justify-content:center;gap:6px;min-height:42px;padding:4px 10px;border-radius:11px;border:1px solid var(--line);background:#142538;color:var(--text);font:700 .84rem Cairo,system-ui,sans-serif;text-decoration:none;cursor:pointer}
button:hover,.btn:hover{border-color:var(--gold)}
button:disabled{opacity:.6;cursor:wait}
.share{grid-column:1/-1;min-height:46px;font-size:.95rem;background:var(--gold);border-color:var(--gold);color:#0b1724}
.mark{grid-column:1/-1;background:transparent;border-style:dashed}
.ask{display:flex;flex-wrap:wrap;gap:8px;padding:9px;margin-top:8px;border-radius:11px;background:rgba(60,201,169,.16);text-align:center}
.ask b{width:100%;font-size:.88rem}
.ask button{flex:1}
#toast{position:fixed;inset-inline:16px;bottom:calc(16px + env(safe-area-inset-bottom));max-width:400px;margin:auto;padding:11px 16px;border-radius:12px;background:var(--gold);color:#0b1724;text-align:center;font-weight:700;opacity:0;transition:opacity .2s;pointer-events:none;z-index:9}
#toast.show{opacity:1}
</style>
</head>
<body>
<main>
<header>
  <div class="title-box">
    <h1>روائع التلاوات الخاشعة</h1>
    <p class="batch-date">دفعة __DATE__</p>
  </div>
  <div class="star-counter" role="status" aria-label="إنجاز اليوم">
    <svg viewBox="0 0 64 64" aria-hidden="true">
      <rect x="12" y="12" width="40" height="40" rx="2" fill="none" stroke="#eab338" stroke-width="4.5"/>
      <rect x="12" y="12" width="40" height="40" rx="2" fill="none" stroke="#eab338" stroke-width="4.5" transform="rotate(45 32 32)"/>
      <rect x="12" y="12" width="40" height="40" rx="2" fill="#101f2f"/>
      <rect x="12" y="12" width="40" height="40" rx="2" fill="#101f2f" transform="rotate(45 32 32)"/>
    </svg>
    <div class="inner"><b id="count">0</b><span>من __COUNT__</span></div>
  </div>
</header>
<nav aria-label="تصفية المقاطع">__TABS__<button id="todo" aria-pressed="false">غير المنشور</button></nav>
<div class="list" id="list">__CARDS__</div>
</main>
<div id="toast" role="status"></div>
<script>
const KEY = 'done-__DAY_KEY__', LABEL = 'مشاركة ونشر';
const cards = [...document.querySelectorAll('.card')], files = new Map();
let done = new Set(), timer, reciter = 'all', todo = false;
try {
  Object.keys(localStorage).forEach(k => {
    if (k.startsWith('done-') && k !== KEY) localStorage.removeItem(k);
  });
  done = new Set(JSON.parse(localStorage.getItem(KEY) || '[]'));
} catch {}
const $ = id => document.getElementById(id);
const ask = (card, show) => card.querySelector('.ask').hidden = !show;

function filter() {
  cards.forEach(c => {
    c.hidden = (reciter !== 'all' && c.dataset.reciter !== reciter) || (todo && done.has(c.dataset.name));
    if (c.hidden) c.querySelector('video').pause();
  });
}
function paint() {
  cards.forEach(c => {
    const d = done.has(c.dataset.name);
    c.classList.toggle('done', d);
    c.querySelector('.mark').textContent = d ? 'تراجع، لسا ما انتشر' : 'علّمه منشور';
  });
  $('count').textContent = cards.filter(c => done.has(c.dataset.name)).length;
  filter();
}
function toast(msg) {
  $('toast').textContent = msg;
  $('toast').classList.add('show');
  clearTimeout(timer);
  timer = setTimeout(() => $('toast').classList.remove('show'), 3000);
}
function setDone(c, value) {
  value ? done.add(c.dataset.name) : done.delete(c.dataset.name);
  try { localStorage.setItem(KEY, JSON.stringify([...done])); } catch {}
  ask(c, false);
  paint();
  if (value && cards.every(x => done.has(x.dataset.name))) toast('ما شاء الله، خلصت دفعة اليوم');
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
      files.delete(name);
      const copied = await copy(text);
      toast(copied ? 'الوصف منسوخ، الصقه عند النشر' : 'تمت المشاركة');
    } else {
      files.delete(name);
      const copied = await copy(text);
      card.querySelector('a[download]').click();
      toast(copied ? 'الوصف منسوخ والفيديو عم ينزل' : 'الفيديو عم ينزل');
    }
    ask(card, true);
    btn.textContent = LABEL;
  } catch (err) {
    if (err.name === 'NotAllowedError' && files.has(name)) {
      btn.textContent = 'الفيديو جاهز، اضغط مرة ثانية';
    } else {
      btn.textContent = LABEL;
      if (err.name !== 'AbortError') toast('ما زبطت المشاركة، جرّب زر التحميل');
    }
  } finally {
    btn.disabled = false;
  }
}

$('list').addEventListener('click', e => {
  const btn = e.target.closest('[data-act]');
  if (!btn) return;
  const card = btn.closest('.card'), act = btn.dataset.act;
  if (act === 'share') share(card, btn);
  if (act === 'mark') setDone(card, !done.has(card.dataset.name));
  if (act === 'yes') setDone(card, true);
  if (act === 'no') ask(card, false);
  if (act === 'copy') copy(card.querySelector('.cap').textContent)
    .then(ok => toast(ok ? 'تم نسخ الوصف' : 'ما انتسخ، انسخه يدوياً'));
});
document.querySelector('nav').addEventListener('click', e => {
  const tab = e.target.closest('button');
  if (!tab) return;
  if (tab.id === 'todo') {
    todo = !todo;
    tab.setAttribute('aria-pressed', todo);
  } else {
    reciter = tab.dataset.r;
    document.querySelectorAll('nav [data-r]').forEach(b => b.setAttribute('aria-pressed', b === tab));
  }
  filter();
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


def generate_html(batch_items):
    version = str(int(time.time()))
    cards, reciters = [], {}

    for idx, item in enumerate(batch_items, start=1):
        name = os.path.basename(item["file_path"])
        url = f"videos/{quote(name)}?v={version}"
        rid = item.get("reciter_id", "minshawi")
        reciter = item.get("reciter_name", "الشيخ محمد صديق المنشاوي")
        label = item.get("reciter_short") or SHORT_NAMES.get(rid, reciter)
        reciters.setdefault(rid, [label, 0])[1] += 1

        if item.get("poster"):
            video = f'src="{url}" poster="videos/{quote(item["poster"])}?v={version}" preload="none"'
        else:
            video = f'src="{url}#t=0.5" preload="metadata"'

        mp3_btn = ""
        if item.get("audio_web"):
            mp3 = item["audio_web"]
            mp3_btn = f'<a class="btn" href="videos/{quote(mp3)}?v={version}" download="{html.escape(mp3)}">{MP3_ICON}الصوت MP3</a>'

        dur_val = round(float(item["duration"]), 1)
        cards.append(f"""
<article class="card" data-reciter="{html.escape(rid)}" data-name="{html.escape(name)}" data-url="{url}">
  <div class="card-head">
    <div class="num-star" aria-hidden="true">
      <svg viewBox="0 0 40 40">
        <rect x="7" y="7" width="26" height="26" rx="2" fill="#eab338"/>
        <rect x="7" y="7" width="26" height="26" rx="2" fill="#eab338" transform="rotate(45 20 20)"/>
      </svg>
      <span>{idx}</span>
    </div>
    <div class="head-info">
      <h2>{html.escape(item["surah_name"])}</h2>
      <div class="meta-line">{html.escape(reciter)} &nbsp;{html.escape(str(item["ayah_range"]))}</div>
      <div class="meta-line">{html.escape(item["style"])} &nbsp;{dur_val} ث</div>
    </div>
  </div>
  <video controls playsinline {video}></video>
  <details><summary>وصف المنشور</summary><div class="cap">{html.escape(item["caption"])}</div></details>
  <div class="ask" hidden><b>نشرته على تيك توك؟</b><button data-act="yes">نعم، نشرته</button><button data-act="no">لسا</button></div>
  <div class="btns">
    <button class="share" data-act="share">مشاركة ونشر</button>
    <button data-act="copy">نسخ الوصف</button>
    <a class="btn" href="{url}" download="{html.escape(name)}">تحميل الفيديو</a>
    {mp3_btn}
    <button class="mark" data-act="mark">علّمه منشور</button>
  </div>
</article>""")

    tabs = f'<button data-r="all" aria-pressed="true">الكل ({len(batch_items)})</button>'
    tabs += "".join(
        f'<button data-r="{html.escape(rid)}" aria-pressed="false">{html.escape(label)} ({count})</button>'
        for rid, (label, count) in reciters.items()
    )

    now = datetime.now()
    day_key = now.strftime("%Y-%m-%d")
    date_label = now.strftime("%d-%m-%Y")
    page = (PAGE.replace("__DATE__", date_label)
                .replace("__DAY_KEY__", day_key)
                .replace("__COUNT__", str(len(batch_items)))
                .replace("__TABS__", tabs)
                .replace("__CARDS__", "".join(cards) or "<p>ما في مقاطع اليوم، شغّل السكربت مرة ثانية.</p>"))

    os.makedirs(DOCS_DIR, exist_ok=True)
    with open(os.path.join(DOCS_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


if __name__ == "__main__":
    from daily_agent import run_daily_batch, BATCH_FILE

    run_daily_batch()

    with open(BATCH_FILE, "r", encoding="utf-8") as f:
        batch_items = json.load(f)

    videos_dir = os.path.join(DOCS_DIR, "videos")
    os.makedirs(videos_dir, exist_ok=True)
    keep_names = set()

    for item in batch_items:
        src_vid = item.get("file_path", "")
        if src_vid and os.path.exists(src_vid):
            vid_name = os.path.basename(src_vid)
            shutil.copy2(src_vid, os.path.join(videos_dir, vid_name))
            keep_names.add(vid_name)

        src_aud = item.get("audio_path", "")
        if src_aud and os.path.exists(src_aud):
            aud_name = os.path.basename(src_aud)
            shutil.copy2(src_aud, os.path.join(videos_dir, aud_name))
            item["audio_web"] = aud_name
            keep_names.add(aud_name)

    for fname in os.listdir(videos_dir):
        if fname not in keep_names:
            try:
                os.remove(os.path.join(videos_dir, fname))
            except OSError:
                pass

    generate_html(batch_items)
