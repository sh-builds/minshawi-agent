import os
import json
import time
from PIL import Image, ImageDraw
import daily_agent

os.makedirs("docs/videos", exist_ok=True)
daily_agent.OUTPUT_DIR = os.path.abspath("docs/videos")
daily_agent.BATCH_FILE = os.path.abspath("docs/batch.json")
daily_agent.run_daily_batch()


def build_pwa_assets():
    # توليد أيقونة تطبيق زمردية وذهبية (512x512)
    size = 512
    c = size // 2
    img = Image.new("RGBA", (size, size), "#0b1a17")
    draw = ImageDraw.Draw(img)

    r1 = 152
    r2 = 215
    sq1 = [(c - r1, c - r1), (c + r1, c - r1), (c + r1, c + r1), (c - r1, c + r1)]
    sq2 = [(c, c - r2), (c + r2, c), (c, c + r2), (c - r2, c)]
    draw.polygon(sq1, outline="#d9b45a", width=14)
    draw.polygon(sq2, outline="#d9b45a", width=14)
    draw.ellipse((c - 86, c - 86, c + 86, c + 86), fill="#0b1a17", outline="#d9b45a", width=12)
    draw.ellipse((c - 22, c - 22, c + 22, c + 22), fill="#d9b45a")
    img.save("docs/icon.png")

    manifest = {
        "name": "تلاوات المنشاوي",
        "short_name": "المنشاوي",
        "start_url": "./",
        "display": "standalone",
        "background_color": "#0b1a17",
        "theme_color": "#0b1a17",
        "icons": [
            {
                "src": "icon.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "any maskable"
            }
        ]
    }
    with open("docs/manifest.json", "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, ensure_ascii=False, indent=2)


build_pwa_assets()

b = []
if os.path.exists(daily_agent.BATCH_FILE):
    with open(daily_agent.BATCH_FILE, encoding="utf-8") as f:
        b = json.load(f)
for x in b:
    x["filename"] = os.path.basename(x["file_path"])

if b:
    valid_files = {x["filename"] for x in b}
    for fname in os.listdir("docs/videos"):
        if fname not in valid_files:
            try:
                os.remove(os.path.join("docs/videos", fname))
            except OSError:
                pass

dj = json.dumps(b, ensure_ascii=False).replace("</", "<\\/")

html = """<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#0b1a17">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="المنشاوي">
<link rel="manifest" href="manifest.json">
<link rel="apple-touch-icon" href="icon.png">
<title>تلاوات المنشاوي</title>
<link href="https://fonts.googleapis.com/css2?family=Amiri:wght@700&family=Tajawal:wght@400;500;700&display=swap" rel="stylesheet">
<style>
:root{color-scheme:light;--bg:#eef3ef;--card:#fff;--ink:#11261f;--soft:#4d655b;--line:#c3d3ca;--accent:#14543f;--on:#fff;--mark:#806012}
@media (prefers-color-scheme:dark){:root{color-scheme:dark;--bg:#0b1a17;--card:#122521;--ink:#f1eee3;--soft:#9db4ab;--line:#2b473f;--accent:#d9b45a;--on:#1a1606;--mark:#d9b45a}}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font:400 1rem/1.6 Tajawal,system-ui,sans-serif;padding-block-end:env(safe-area-inset-bottom)}
header{text-align:center;padding:calc(16px + env(safe-area-inset-top)) 16px 0}
h1{margin:0;font:700 1.9rem/1.6 Amiri,serif}
header p,.meta,#count{margin:0;color:var(--soft);font-size:.9rem}
nav{position:sticky;top:0;z-index:2;background:var(--bg);border-block-end:1px solid var(--line);text-align:center;padding:env(safe-area-inset-top) 8px 8px}
#marks{display:flex;justify-content:center;gap:8px;padding-block:4px}
.mark{min-width:52px;min-height:48px;padding:2px 10px;border:1.5px solid transparent;border-radius:14px;background:none;color:var(--soft);font:700 1.85rem/1.2 Amiri,serif;cursor:pointer;transition:all .2s ease}
.mark:hover{border-color:var(--line);color:var(--ink)}
.mark.on{color:var(--mark);border-color:color-mix(in srgb,var(--mark) 45%,transparent)}
.mark.active{background:var(--mark);color:var(--on);border-color:var(--mark);box-shadow:0 4px 14px rgba(217,180,90,.35);transform:scale(1.06)}
main{max-width:1100px;margin-inline:auto;padding:20px 16px;display:grid;gap:22px;grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr));align-items:start}
.tip{grid-column:1/-1;margin:0;text-align:center;color:var(--soft)}
article{background:var(--card);border:1.5px solid var(--line);border-radius:20px;padding:12px;scroll-margin-top:110px;transition:border-color .25s ease,box-shadow .25s ease,transform .25s ease}
article.done{border-color:color-mix(in srgb,var(--mark) 65%,transparent)}
article.active{border-color:var(--mark);box-shadow:0 0 0 3px var(--mark),0 14px 32px rgba(217,180,90,.25);transform:translateY(-4px)}
video{display:block;width:100%;aspect-ratio:9/16;max-height:62vh;object-fit:contain;background:#000;border-radius:10px}
h2{margin:8px 0 0;font:700 1.45rem/1.8 Amiri,serif}
textarea{width:100%;margin-block:10px;padding:10px;resize:vertical;background:transparent;color:var(--ink);border:1px solid var(--line);border-radius:10px;font:inherit;font-size:.9rem}
.act{display:flex;align-items:center;justify-content:center;min-height:48px;padding:6px;border-radius:10px;border:1px solid var(--line);background:transparent;color:var(--ink);font:700 .9rem Tajawal,system-ui,sans-serif;text-align:center;text-decoration:none;cursor:pointer;transition:transform .15s}
.act:hover{border-color:var(--mark)}
.act:active{transform:scale(.97)}
.sh{width:100%;min-height:54px;font-size:1.05rem;background:var(--accent);border-color:var(--accent);color:var(--on)}
.sh.wait{opacity:.65}
.row{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-block-start:8px}
.done .tg{border-color:var(--mark);color:var(--mark)}
:focus-visible{outline:3px solid var(--mark);outline-offset:2px}
.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
@media (prefers-reduced-motion:reduce){html{scroll-behavior:auto}.act,.mark,article{transition:none}}
</style>
</head>
<body>
<header>
  <h1>تلاوات المنشاوي</h1>
  <p>آخر تحديث: <span id="when"></span></p>
</header>
<nav aria-label="فيديوهات اليوم">
  <div id="marks"></div>
  <p id="count" aria-live="polite"></p>
</nav>
<main id="list">
  <p class="tip">اضغط «نشر على تيك توك»، اختر TikTok من قائمة المشاركة، والصق الوصف.</p>
</main>
<script id="bdata" type="application/json">__DATA__</script>
<script>
const B = JSON.parse(document.getElementById("bdata").textContent);
const C = {}, P = {};
const $ = id => document.getElementById(id);
const SHARE = "نشر على تيك توك";
let done = {};
try { done = JSON.parse(localStorage.getItem("published")) || {}; } catch (e) {}

$("when").textContent = new Date(__BUILT__).toLocaleString("ar", {weekday:"long", day:"numeric", month:"long", hour:"numeric", minute:"2-digit"});

function selectCard(i, scroll = true) {
  document.querySelectorAll(".mark").forEach((el, idx) => {
    const isAct = idx === i;
    el.classList.toggle("active", isAct);
    el.setAttribute("aria-current", isAct ? "true" : "false");
  });
  document.querySelectorAll("article").forEach((el, idx) => {
    el.classList.toggle("active", idx === i);
  });
  if (scroll && $("card-" + i)) {
    $("card-" + i).scrollIntoView({ behavior: "smooth", block: "center" });
  }
}

B.forEach((v, i) => {
  $("list").insertAdjacentHTML("beforeend", `
  <article id="card-${i}" data-idx="${i}">
    <video controls playsinline preload="metadata" src="videos/${v.filename}#t=0.5"></video>
    <h2>${v.surah_name}</h2>
    <p class="meta">${v.style}</p>
    <p class="meta">الآيات ${v.ayah_range}، المدة ${Math.round(v.duration)} ثانية</p>
    <label class="sr" for="txt-${i}">وصف الفيديو</label>
    <textarea id="txt-${i}" rows="4" readonly></textarea>
    <button id="btn-${i}" class="act sh wait">جاري التجهيز…</button>
    <div class="row">
      <button class="act cp">نسخ الوصف</button>
      <a class="act" href="videos/${v.filename}" download="${v.filename}">حفظ الفيديو</a>
      <button class="act tg"></button>
    </div>
  </article>`);
  const card = $("card-" + i);
  $("txt-" + i).value = v.caption;
  $("btn-" + i).onclick = e => { selectCard(i, false); sh(i, e.currentTarget); };
  card.querySelector(".cp").onclick = e => { selectCard(i, false); cp(i, e.currentTarget); };
  card.querySelector(".tg").onclick = () => { selectCard(i, false); toggle(v.id); };

  const m = document.createElement("button");
  m.className = "mark";
  m.textContent = "۝" + (i + 1).toLocaleString("ar-EG");
  m.setAttribute("aria-label", "الفيديو " + (i + 1) + ": " + v.surah_name);
  m.onclick = () => selectCard(i, true);
  $("marks").append(m);
});

if (!B.length) $("list").innerHTML = '<p class="tip">لا توجد فيديوهات في هذه الدفعة. شغّل التوليد من جديد ثم حدّث الصفحة.</p>';

function paint() {
  let n = 0;
  B.forEach((v, i) => {
    const d = !!done[v.id];
    if (d) n++;
    $("card-" + i).classList.toggle("done", d);
    $("marks").children[i].classList.toggle("on", d);
    const t = $("card-" + i).querySelector(".tg");
    t.textContent = d ? "✓ منشور" : "علّم كمنشور";
    t.setAttribute("aria-pressed", d);
  });
  $("count").textContent = B.length ? "نشرت " + n + " من " + B.length : "";
}

function toggle(id) {
  if (done[id]) delete done[id]; else done[id] = true;
  try { localStorage.setItem("published", JSON.stringify(done)); } catch (e) {}
  paint();
}

function markDone(id) {
  if (!done[id]) {
    done[id] = true;
    try { localStorage.setItem("published", JSON.stringify(done)); } catch (e) {}
    paint();
  }
}

function copyGuaranteed(i) {
  const ta = $("txt-" + i);
  const text = B[i].caption;
  let ok = false;
  if (ta) {
    ta.focus({preventScroll: true});
    ta.select();
    ta.setSelectionRange(0, 99999);
    try { ok = document.execCommand("copy"); } catch (e) {}
    window.getSelection()?.removeAllRanges();
  }
  if (!ok && navigator.clipboard) {
    navigator.clipboard.writeText(text).catch(() => {});
    ok = true;
  }
  return ok;
}

function preloadOne(i) {
  if (C[i]) return Promise.resolve();
  return P[i] || (P[i] = (async () => {
    const btn = $("btn-" + i);
    try {
      const r = await fetch("videos/" + B[i].filename);
      if (!r.ok) { btn.textContent = "الفيديو غير متوفر"; return; }
      const bl = await r.blob();
      C[i] = new File([bl], B[i].filename, { type: "video/mp4" });
      btn.classList.remove("wait");
      btn.textContent = SHARE;
    } catch (e) {
      btn.textContent = "تعذر التجهيز، اضغط للمحاولة";
    } finally {
      delete P[i];
    }
  })());
}

function cp(i, b) {
  b.textContent = copyGuaranteed(i) ? "✓ انتسخ" : "تعذر النسخ";
  setTimeout(() => b.textContent = "نسخ الوصف", 2000);
}

async function sh(i, b) {
  copyGuaranteed(i);
  if (!C[i]) {
    b.textContent = "لحظة، يجهز…";
    await preloadOne(i);
    if (C[i]) b.textContent = "انتسخ الوصف، اضغط للمشاركة";
    return;
  }
  b.textContent = "انتسخ الوصف، جاري المشاركة";
  if (navigator.canShare && navigator.canShare({ files: [C[i]] })) {
    try {
      await navigator.share({ files: [C[i]] });
      markDone(B[i].id);
      b.textContent = SHARE;
      return;
    } catch (e) {
      if (e.name === "AbortError") { b.textContent = SHARE; return; }
    }
  }
  const a = document.createElement("a");
  a.href = URL.createObjectURL(C[i]);
  a.download = B[i].filename;
  a.click();
  markDone(B[i].id);
  b.textContent = "انحفظ الفيديو وانتسخ الوصف";
}

document.addEventListener("play", e => {
  document.querySelectorAll("video").forEach(x => { if (x !== e.target) x.pause(); });
  const card = e.target.closest("article");
  if (card && card.dataset.idx !== undefined) {
    selectCard(Number(card.dataset.idx), false);
  }
}, true);

paint();
(async () => {
  for (let i = 0; i < B.length; i++) await preloadOne(i);
})();
</script>
</body>
</html>""".replace("__BUILT__", str(int(time.time() * 1000))).replace("__DATA__", dj)

with open("docs/index.html", "w", encoding="utf-8") as f:
    f.write(html)
