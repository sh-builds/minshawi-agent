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
MONTHS = "كانون الثاني,شباط,آذار,نيسان,أيار,حزيران,تموز,آب,أيلول,تشرين الأول,تشرين الثاني,كانون الأول".split(",")
MP3_ICON = '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" aria-hidden="true"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>'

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
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Amiri:wght@700&family=Aref+Ruqaa:wght@700&family=Cairo:wght@400;700&display=swap">
<title>روائع التلاوات الخاشعة - __DATE__</title>
<style>
:root{color-scheme:dark;--ink:#07131f;--panel:#0e2235;--line:rgba(224,184,102,.22);--gold:#e0b866;--text:#f4eee0;--muted:#b4c4d4;--teal:#3cc9a9}
*{box-sizing:border-box}
[hidden]{display:none!important}
body{margin:0;min-height:100vh;color:var(--text);font-family:Cairo,system-ui,sans-serif;line-height:1.6;background:radial-gradient(80% 480px at 50% 0,#1a4268,transparent) no-repeat,var(--ink)}
main{max-width:1500px;margin:auto;padding:calc(20px + env(safe-area-inset-top)) 16px calc(90px + env(safe-area-inset-bottom))}
header{text-align:center}
h1{margin:0;font:700 clamp(2rem,7vw,3.2rem)/1.5 'Aref Ruqaa',serif;color:var(--gold)}
header p{margin:0;color:var(--muted)}
header p::before,header p::after{content:'۞';color:var(--gold);margin-inline:10px}
.progress{max-width:340px;margin:12px auto 0;font-size:.9rem}
.bar{height:8px;margin-top:4px;border-radius:9px;background:#ffffff1a;overflow:hidden}
.bar i{display:block;height:100%;width:0;background:var(--teal);transition:width .3s}
nav{position:sticky;top:env(safe-area-inset-top,0px);z-index:5;display:flex;justify-content:flex-start;gap:8px;overflow-x:auto;padding:12px 4px;margin-bottom:14px;background:var(--ink);scrollbar-width:none}
nav::-webkit-scrollbar{display:none}
@media(min-width:768px){nav{justify-content:center}}
.list{display:grid;gap:18px;align-items:start;grid-template-columns:repeat(auto-fill,minmax(min(100%,270px),1fr))}
.card{padding:14px;border-radius:22px;background:var(--panel);border:1px solid var(--line);box-shadow:0 10px 30px #0006}
.card.active{border-color:var(--gold)}
.card.done{order:1;border-color:var(--teal)}
.done video{opacity:.45}
h2{display:flex;justify-content:space-between;align-items:center;margin:0;font:700 1.55rem/1.8 Amiri,serif;color:var(--gold)}
.done h2::after{content:'✓ منشور';font:700 .8rem Cairo,sans-serif;color:var(--teal)}
.meta{display:flex;flex-wrap:wrap;column-gap:16px;margin-bottom:10px;font-size:.875rem;color:var(--muted)}
.meta span:first-child{width:100%;color:var(--text)}
video{display:block;width:min(100%,calc(55vh * 9 / 16));aspect-ratio:9/16;margin:auto;background:#000;border-radius:14px}
summary{cursor:pointer;padding:11px 4px;font-size:.9rem;color:var(--muted)}
.cap{white-space:pre-wrap;overflow-wrap:anywhere;font-size:.9rem;line-height:1.8;padding:0 4px 12px}
.btns{display:grid;grid-template-columns:1fr 1fr;gap:8px;align-items:start}
button,.btn{display:flex;align-items:center;justify-content:center;gap:6px;min-height:46px;padding:4px 8px;border-radius:12px;border:1px solid var(--line);background:transparent;color:var(--text);font:700 .875rem Cairo,system-ui,sans-serif;text-decoration:none;cursor:pointer}
button:hover,.btn:hover{border-color:var(--gold)}
button:disabled{opacity:.6;cursor:wait}
:focus-visible{outline:3px solid var(--teal);outline-offset:2px}
.share{grid-column:1/-1;min-height:54px;font-size:1.05rem;background:var(--gold);color:var(--ink)}
.dl div{display:grid;gap:8px;margin-top:8px}
.mark{grid-column:1/-1;border-style:dashed}
.ask{display:flex;flex-wrap:wrap;gap:8px;padding:10px;margin-bottom:8px;border-radius:12px;background:#3cc9a926;text-align:center}
.ask b{width:100%}
.ask button{flex:1}
nav button{flex:none;min-height:44px;padding-inline:16px;border-radius:99px}
nav button[aria-pressed=true]{background:var(--gold);color:var(--ink)}
#toast{position:fixed;inset-inline:16px;bottom:calc(16px + env(safe-area-inset-bottom));max-width:420px;margin:auto;padding:12px 16px;border-radius:12px;background:var(--text);color:var(--ink);text-align:center;font-weight:700;opacity:0;transition:opacity .2s;pointer-events:none;z-index:9}
#toast.show{opacity:1}
@media(prefers-reduced-motion:reduce){*{transition:none!important}}
</style>
</head>
<body>
<main>
<header>
  <h1>روائع التلاوات الخاشعة</h1><p>دفعة __DATE__</p>
  <div class="progress" role="status">نشرت <b id="count">0</b> من __COUNT__<div class="bar"><i id="bar"></i></div></div>
</header>
<nav aria-label="تصفية المقاطع">__TABS__<button id="todo" aria-pressed="false">غير المنشور فقط</button></nav>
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
  const n = cards.filter(c => done.has(c.dataset.name)).length;
  $('count').textContent = n;
  $('bar').style.width = (cards.length ? n / cards.length * 100 : 0) + '%';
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
      toast(copied ? 'الوصف منسوخ، الصقه عند النشر' : 'تمت المشاركة — اضغط نسخ الوصف إذا لزم');
    } else {
      files.delete(name);
      const copied = await copy(text);
      card.querySelector('a[download]').click();
      toast(copied ? 'الوصف منسوخ والفيديو عم ينزل' : 'الفيديو عم ينزل — اضغط نسخ الوصف');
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
document.addEventListener('click', e => {
  const clickedDl = e.target.closest('details.dl');
  const clickedDownloadLink = e.target.closest('details.dl a[download]');
  document.querySelectorAll('details.dl[open]').forEach(d => {
    if (d !== clickedDl || clickedDownloadLink) d.open = false;
  });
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


def fmt_ayah(value):
    nums = re.findall(r"\d+", str(value))
    if not nums:
        return str(value)
    first, last = nums[0], nums[-1]
    return f"الآية {first}" if first == last else f"الآيات {first} إلى {last}"


def fmt_time(seconds):
    minutes, secs = divmod(round(float(seconds)), 60)
    return f"{minutes}:{secs:02d}"


def generate_html(batch_items):
    version = str(int(time.time()))
    cards, reciters = [], {}

    for item in batch_items:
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

        cards.append(f"""
<article class="card" data-reciter="{html.escape(rid)}" data-name="{html.escape(name)}" data-url="{url}">
  <h2>{html.escape(item["surah_name"])}</h2>
  <div class="meta"><span>{html.escape(reciter)}</span><span>{html.escape(fmt_ayah(item["ayah_range"]))}</span><span>المدة {fmt_time(item["duration"])}</span><span>{html.escape(item["style"])}</span></div>
  <video controls playsinline {video}></video>
  <details><summary>وصف المنشور</summary><div class="cap">{html.escape(item["caption"])}</div></details>
  <div class="ask" hidden><b>نشرته على تيك توك؟</b><button data-act="yes">نعم، نشرته</button><button data-act="no">لسا</button></div>
  <div class="btns">
    <button class="share" data-act="share">مشاركة ونشر</button>
    <button data-act="copy">نسخ الوصف</button>
    <details class="dl"><summary class="btn">تحميل ▾</summary><div>
      <a class="btn" href="{url}" download="{html.escape(name)}">الفيديو</a>
      {mp3_btn}
    </div></details>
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
    page = (PAGE.replace("__DATE__", f"{now.day} {MONTHS[now.month - 1]} {now.year}")
                .replace("__DAY_KEY__", day_key)
                .replace("__COUNT__", str(len(batch_items)))
                .replace("__VER__", version)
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
