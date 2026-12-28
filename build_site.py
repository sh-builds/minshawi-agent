import os
import sys
import json
import html
import shutil
from datetime import datetime
from PIL import Image, ImageDraw
import daily_agent

try:
    sys.stdout.reconfigure(line_buffering=True)
except Exception:
    pass

DOCS_DIR = "docs"
VIDEOS_WEB_DIR = os.path.join(DOCS_DIR, "videos")


def build_pwa_assets():
    os.makedirs(DOCS_DIR, exist_ok=True)
    icon_path = os.path.join(DOCS_DIR, "icon.png")

    size = 512
    img = Image.new("RGBA", (size, size), (15, 23, 42, 255))
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle([24, 24, size - 24, size - 24], radius=110, fill=(16, 185, 129, 255))
    draw.rounded_rectangle([42, 42, size - 42, size - 42], radius=95, fill=(15, 23, 42, 255))

    cx, cy = size // 2, size // 2 - 15
    draw.ellipse([cx - 125, cy - 125, cx + 125, cy + 125], fill=(245, 158, 11, 255))
    draw.ellipse([cx - 88, cy - 142, cx + 142, cy + 88], fill=(15, 23, 42, 255))
    draw.polygon([(cx + 68, cy - 45), (cx + 80, cy - 18), (cx + 108, cy - 18), (cx + 85, cy), (cx + 94, cy + 28), (cx + 68, cy + 12), (cx + 42, cy + 28), (cx + 51, cy), (cx + 28, cy - 18), (cx + 56, cy - 18)], fill=(245, 158, 11, 255))

    img.save(icon_path)

    manifest = {
        "name": "روائع التلاوات الخاشعة",
        "short_name": "تلاوات خاشعة",
        "start_url": "./",
        "display": "standalone",
        "background_color": "#0f172a",
        "theme_color": "#0f172a",
        "orientation": "portrait",
        "icons": [
            {
                "src": "icon.png",
                "sizes": "512x512",
                "type": "image/png",
                "purpose": "any maskable"
            }
        ]
    }
    with open(os.path.join(DOCS_DIR, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)


def generate_html(batch_items):
    today_str = datetime.now().strftime("%Y-%m-%d")
    cards_html = []

    for idx, item in enumerate(batch_items, start=1):
        video_filename = os.path.basename(item["file_path"])
        rel_video_path = f"videos/{video_filename}"
        reciter_id = html.escape(item.get("reciter_id", "minshawi"))
        reciter_name = html.escape(item.get("reciter_name", "الشيخ محمد صديق المنشاوي"))
        surah = html.escape(item["surah_name"])
        ayah_range = html.escape(item["ayah_range"])
        style = html.escape(item["style"])
        duration = item["duration"]
        caption_escaped = html.escape(item["caption"])

        cards_html.append(f"""
        <div class="card" id="card-{idx}" data-reciter="{reciter_id}">
            <div class="card-header">
                <div>
                    <div class="reciter-badge">🎙️ {reciter_name}</div>
                    <div class="title">{idx}. {surah} ({ayah_range})</div>
                </div>
                <span class="badge">{style} • {duration}ث</span>
            </div>
            <video controls playsinline preload="auto" src="{rel_video_path}" onplay="markSelected('card-{idx}')"></video>
            <div class="caption-box" id="cap-{idx}">{caption_escaped}</div>
            <div class="actions">
                <button class="btn btn-tiktok" onclick="shareToTikTok('card-{idx}', '{rel_video_path}', '{video_filename}', 'cap-{idx}', this)">
                    🎵 نشر على تيك توك + نسخ الوصف
                </button>
                <a class="btn btn-download" href="{rel_video_path}" download="{video_filename}" onclick="markSelected('card-{idx}')">
                    ⬇️ حفظ
                </a>
                <button class="btn btn-copy" onclick="copyCaption('card-{idx}', 'cap-{idx}', this)">
                    📋 نسخ
                </button>
            </div>
        </div>
        """)

    page = f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
    <meta name="theme-color" content="#0f172a">
    <meta name="apple-mobile-web-app-capable" content="yes">
    <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
    <meta name="apple-mobile-web-app-title" content="تلاوات خاشعة">
    <link rel="manifest" href="manifest.json">
    <link rel="apple-touch-icon" href="icon.png">
    <title>روائع التلاوات الخاشعة - {today_str}</title>
    <style>
        * {{ box-sizing: border-box; font-family: system-ui, -apple-system, 'Segoe UI', Tahoma, sans-serif; }}
        body {{
            margin: 0; padding: 14px; background: #0f172a; color: #f8fafc;
            max-width: 540px; margin-inline: auto; padding-bottom: 40px;
        }}
        header {{
            text-align: center; padding: 12px 0 10px;
        }}
        header h1 {{ margin: 0; font-size: 1.25rem; color: #38bdf8; }}
        header p {{ margin: 5px 0 0; font-size: 0.85rem; color: #94a3b8; }}
        .tabs {{
            display: flex; gap: 6px; overflow-x: auto; padding: 8px 2px 14px;
            scrollbar-width: none; position: sticky; top: 0; background: #0f172a; z-index: 10;
        }}
        .tabs::-webkit-scrollbar {{ display: none; }}
        .tab-btn {{
            flex: 0 0 auto; padding: 8px 14px; border-radius: 20px;
            border: 1px solid #334155; background: #1e293b; color: #cbd5e1;
            font-size: 0.83rem; font-weight: 700; cursor: pointer; transition: all 0.2s;
        }}
        .tab-btn.active {{
            background: #10b981; color: #052e16; border-color: #10b981;
        }}
        .card {{
            background: #1e293b; border-radius: 16px; padding: 14px; margin-bottom: 18px;
            box-shadow: 0 6px 18px rgba(0,0,0,0.35); border: 2px solid #334155;
            transition: all 0.25s ease;
        }}
        .card.hidden {{ display: none; }}
        .card.selected {{
            border-color: #10b981;
            background: #162a2d;
            box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.25), 0 8px 22px rgba(0,0,0,0.45);
        }}
        .card-header {{
            display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; margin-bottom: 10px;
        }}
        .reciter-badge {{
            font-size: 0.82rem; font-weight: 700; color: #fbbf24; margin-bottom: 3px;
        }}
        .title {{ font-weight: 700; font-size: 1.02rem; color: #f1f5f9; }}
        .badge {{
            background: #0284c7; color: #fff; font-size: 0.72rem;
            padding: 4px 9px; border-radius: 20px; font-weight: 600; white-space: nowrap;
        }}
        video {{
            width: 100%; border-radius: 12px; background: #000;
            max-height: 440px; display: block;
        }}
        .caption-box {{
            background: #0f172a; border: 1px solid #334155; border-radius: 10px;
            padding: 10px; margin: 10px 0; font-size: 0.86rem; line-height: 1.5;
            white-space: pre-wrap; color: #cbd5e1;
        }}
        .actions {{ display: flex; gap: 8px; flex-wrap: wrap; }}
        .btn {{
            flex: 1 1 auto; text-align: center; padding: 11px 10px; border-radius: 10px;
            font-weight: 700; font-size: 0.88rem; text-decoration: none;
            border: none; cursor: pointer; display: inline-flex; align-items: center;
            justify-content: center; gap: 5px;
        }}
        .btn-tiktok {{ flex: 1 1 100%; background: #10b981; color: #052e16; font-size: 0.95rem; }}
        .btn-download {{ background: #3b82f6; color: #fff; }}
        .btn-copy {{ background: #475569; color: #f8fafc; }}
        .btn:active {{ transform: scale(0.98); }}
    </style>
</head>
<body>
    <header>
        <h1>🌙 روائع التلاوات الخاشعة</h1>
        <p>دفعة اليوم: {today_str} ({len(batch_items)} قراء مميزين)</p>
    </header>

    <div class="tabs">
        <button class="tab-btn active" onclick="filterReciter('all', this)">الكل ({len(batch_items)})</button>
        <button class="tab-btn" onclick="filterReciter('minshawi', this)">المنشاوي</button>
        <button class="tab-btn" onclick="filterReciter('abdulbasit', this)">عبد الباسط</button>
        <button class="tab-btn" onclick="filterReciter('husary', this)">الحصري</button>
        <button class="tab-btn" onclick="filterReciter('dosari', this)">الدوسري</button>
        <button class="tab-btn" onclick="filterReciter('qatami', this)">القطامي</button>
    </div>

    {''.join(cards_html)}

    <script>
        function filterReciter(reciterId, btn) {{
            document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            document.querySelectorAll('.card').forEach(card => {{
                if (reciterId === 'all' || card.dataset.reciter === reciterId) {{
                    card.classList.remove('hidden');
                }} else {{
                    card.classList.add('hidden');
                }}
            }});
        }}

        function markSelected(cardId) {{
            document.querySelectorAll('.card').forEach(c => c.classList.remove('selected'));
            const card = document.getElementById(cardId);
            if (card) card.classList.add('selected');
        }}

        async function copyTextSafe(text) {{
            try {{
                await navigator.clipboard.writeText(text);
            }} catch (e) {{
                const ta = document.createElement('textarea');
                ta.value = text;
                document.body.appendChild(ta);
                ta.select();
                document.execCommand('copy');
                document.body.removeChild(ta);
            }}
        }}

        async function copyCaption(cardId, elemId, btn) {{
            markSelected(cardId);
            const text = document.getElementById(elemId).innerText;
            await copyTextSafe(text);
            const orig = btn.innerText;
            btn.innerText = '✅ تم النسخ';
            setTimeout(() => btn.innerText = orig, 2000);
        }}

        async function shareToTikTok(cardId, videoUrl, fileName, capId, btn) {{
            markSelected(cardId);
            const orig = btn.innerText;
            const captionText = document.getElementById(capId).innerText;
            await copyTextSafe(captionText);

            btn.innerText = '⏳ جاري تجهيز الفيديو...';
            try {{
                const resp = await fetch(videoUrl);
                const blob = await resp.blob();
                const file = new File([blob], fileName, {{ type: 'video/mp4' }});

                if (navigator.canShare && navigator.canShare({{ files: [file] }})) {{
                    await navigator.share({{
                        files: [file],
                        title: 'تلاوة خاشعة',
                        text: captionText
                    }});
                    btn.innerText = '✅ تم النسخ والمشاركة';
                    setTimeout(() => btn.innerText = orig, 2500);
                    return;
                }}
            }} catch (err) {{
                if (err && err.name === 'AbortError') {{
                    btn.innerText = orig;
                    return;
                }}
            }}

            const a = document.createElement('a');
            a.href = videoUrl;
            a.download = fileName;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            btn.innerText = '✅ تم نسخ الوصف وحفظ الفيديو';
            setTimeout(() => btn.innerText = orig, 3000);
        }}
    </script>
</body>
</html>"""

    os.makedirs(DOCS_DIR, exist_ok=True)
    with open(os.path.join(DOCS_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


def main():
    daily_agent.run_daily_batch()

    if not os.path.exists(daily_agent.BATCH_FILE):
        raise RuntimeError("لم يتم العثور على pending_batch.json بعد التشغيل.")

    with open(daily_agent.BATCH_FILE, "r", encoding="utf-8") as f:
        batch = json.load(f)

    if os.path.exists(VIDEOS_WEB_DIR):
        shutil.rmtree(VIDEOS_WEB_DIR)
    os.makedirs(VIDEOS_WEB_DIR, exist_ok=True)

    for item in batch:
        src = item["file_path"]
        dst = os.path.join(VIDEOS_WEB_DIR, os.path.basename(src))
        shutil.copy2(src, dst)

    build_pwa_assets()
    generate_html(batch)
    print(f"🌐 تم بناء التطبيق وتحديث القائمة لـ {len(batch)} قراء بنجاح!")


if __name__ == "__main__":
    main()
