import os
import json
import daily_agent

os.makedirs("docs/videos", exist_ok=True)
daily_agent.OUTPUT_DIR = os.path.abspath("docs/videos")
daily_agent.BATCH_FILE = os.path.abspath("docs/batch.json")
daily_agent.run_daily_batch()

b = json.load(open(daily_agent.BATCH_FILE, encoding="utf-8")) if os.path.exists(daily_agent.BATCH_FILE) else []
for x in b:
    x["filename"] = os.path.basename(x["file_path"])

dj = json.dumps(b, ensure_ascii=False).replace("</", "<\\/")

html = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>تلاوات المنشاوي</title>
<style>
body{{font-family:system-ui;background:#0f172a;color:#f8fafc;margin:0;padding:16px}}
h1{{text-align:center;font-size:1.3rem}}
.card{{background:#1e293b;border-radius:14px;padding:14px;margin:0 auto 18px;max-width:480px;border:1px solid #334155}}
video{{width:100%;max-height:420px;border-radius:10px;background:#000}}
textarea{{width:100%;box-sizing:border-box;background:#0f172a;color:#e2e8f0;border:1px solid #334155;border-radius:8px;padding:8px;margin:8px 0;font-family:inherit}}
.row{{display:flex;gap:8px}}
button,a.dl{{flex:1;padding:12px;border:none;border-radius:10px;font-weight:bold;font-size:0.9rem;cursor:pointer;text-align:center;text-decoration:none}}
.sh{{background:#fe2c55;color:#fff;flex:2}}
.cp{{background:#334155;color:#fff}}
.dl{{background:#0284c7;color:#fff}}
</style>
</head>
<body>
<h1>🕌 تلاوات المنشاوي اليومية</h1>
<div id="list"></div>
<script id="bdata" type="application/json">{dj}</script>
<script>
const B = JSON.parse(document.getElementById("bdata").textContent);
const C = {{}};
document.getElementById("list").innerHTML = B.map((v, i) => `
<div class="card">
  <video controls playsinline preload="metadata" src="videos/${{v.filename}}#t=0.5"></video>
  <h3>📖 ${{v.surah_name}} (${{v.ayah_range}})</h3>
  <textarea rows="4" readonly>${{v.caption}}</textarea>
  <div class="row">
    <button class="sh" onclick="sh(${{i}},this)">📲 نشر على تيك توك</button>
    <button class="cp" onclick="cp(${{i}},this)">📋 نسخ</button>
    <a class="dl" href="videos/${{v.filename}}" download="${{v.filename}}">⬇️ حفظ</a>
  </div>
</div>`).join("");

async function cp(i, b) {{
  await navigator.clipboard.writeText(B[i].caption);
  b.textContent = "✅ نُسخ";
}}

async function sh(i, b) {{
  try {{ await navigator.clipboard.writeText(B[i].caption); }} catch (e) {{}}
  if (!C[i]) {{
    b.disabled = true;
    b.textContent = "⏳ جاري التجهيز...";
    const r = await fetch("videos/" + B[i].filename);
    if (!r.ok) {{
      b.disabled = false;
      b.textContent = "❌ الفيديو غير متوفر";
      return;
    }}
    const bl = await r.blob();
    C[i] = new File([bl], B[i].filename, {{ type: "video/mp4" }});
    b.disabled = false;
  }}
  if (navigator.canShare && navigator.canShare({{ files: [C[i]] }})) {{
    try {{
      await navigator.share({{ files: [C[i]], title: B[i].surah_name, text: B[i].caption }});
      b.textContent = "✅ تم فتح المشاركة";
      return;
    }} catch (e) {{
      if (e.name === "NotAllowedError") {{
        b.textContent = "🚀 اضغط الآن لاختيار TikTok";
        return;
      }}
    }}
  }} else {{
    const a = document.createElement("a");
    a.href = URL.createObjectURL(C[i]);
    a.download = B[i].filename;
    a.click();
    b.textContent = "⬇️ حُفظ ونُسخ الوصف";
  }}
}}
</script>
</body>
</html>"""

with open("docs/index.html", "w", encoding="utf-8") as f:
    f.write(html)
