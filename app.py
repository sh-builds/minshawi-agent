import os
import json
import shutil
import threading
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.cookies import SimpleCookie
from urllib.parse import urlparse, parse_qs
from apscheduler.schedulers.background import BackgroundScheduler
import daily_agent

BATCH_FILE = "pending_batch.json"
OUTPUT_DIR = "daily_videos"
ACCESS_PIN = os.getenv("ACCESS_PIN", "1234")
PORT = int(os.getenv("PORT", "8080"))

os.makedirs(OUTPUT_DIR, exist_ok=True)

GEN_LOCK = threading.Lock()
IS_GENERATING = False
LAST_ERROR = ""


def load_batch():
    if os.path.exists(BATCH_FILE):
        with open(BATCH_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_batch(batch):
    with open(BATCH_FILE, "w", encoding="utf-8") as f:
        json.dump(batch, f, ensure_ascii=False, indent=2)


def background_generate():
    global IS_GENERATING, LAST_ERROR
    if not GEN_LOCK.acquire(blocking=False):
        return
    IS_GENERATING = True
    LAST_ERROR = ""
    try:
        daily_agent.run_daily_batch()
    except Exception as e:
        LAST_ERROR = str(e)
        print(f"❌ خطأ أثناء التوليد: {e}")
    finally:
        IS_GENERATING = False
        GEN_LOCK.release()


def trigger_generation_async():
    if not IS_GENERATING:
        t = threading.Thread(target=background_generate, daemon=True)
        t.start()


def render_login_html(error=False):
    err_msg = "<p style='color:#f87171;margin:0 0 12px;'>الرمز غير صحيح</p>" if error else ""
    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>دخول — تلاوات المنشاوي</title>
<style>
    body {{ font-family: system-ui, sans-serif; background: #0f172a; color: #f8fafc; display: flex; align-items: center; justify-content: center; height: 100vh; margin: 0; padding: 16px; }}
    .box {{ background: #1e293b; padding: 28px; border-radius: 16px; width: 100%; max-width: 340px; text-align: center; border: 1px solid #334155; }}
    input {{ width: 100%; box-sizing: border-box; padding: 12px; font-size: 1.2rem; text-align: center; border-radius: 10px; border: 1px solid #475569; background: #0f172a; color: white; margin-bottom: 14px; }}
    button {{ width: 100%; padding: 12px; background: #2563eb; color: white; border: none; border-radius: 10px; font-size: 1rem; font-weight: bold; cursor: pointer; }}
</style>
</head>
<body>
    <form class="box" method="POST" action="/login">
        <h2>🕌 تلاوات المنشاوي</h2>
        <p style="color:#94a3b8;font-size:0.9rem;">أدخل رمز الدخول الخاص بك</p>
        {err_msg}
        <input type="password" name="pin" inputmode="numeric" placeholder="••••" required autofocus>
        <button type="submit">دخول</button>
    </form>
</body>
</html>"""


def render_dashboard_html():
    batch = load_batch()
    status_banner = ""
    if IS_GENERATING:
        status_banner = "<div class='banner info'>⏳ جاري توليد 5 فيديوهات جديدة الآن... ستتحدث الصفحة تلقائياً عند الانتهاء.</div>"
    elif LAST_ERROR:
        status_banner = f"<div class='banner err'>⚠️ آخر عملية توليد توقفت: {LAST_ERROR}</div>"

    cards_html = ""
    if not batch and not IS_GENERATING:
        cards_html = "<p class='empty'>لا توجد فيديوهات حالياً. اضغط على زر (توليد 5 فيديوهات جديدة) بالأعلى.</p>"

    for clip in batch:
        filename = os.path.basename(clip["file_path"])
        status = clip.get("status", "pending")
        video_exists = os.path.exists(clip["file_path"])

        if status == "rejected":
            continue

        done_badge = "<span class='done-tag'>✅ تم النشر</span>" if status == "published" else ""
        player_html = (
            f"<video controls playsinline preload='metadata' src='/video/{filename}'></video>"
            if video_exists else "<div class='no-video'>الملف غير متوفر</div>"
        )

        cards_html += f"""
        <div class='card'>
            <div class='video-wrap'>{player_html}</div>
            <div class='info'>
                <div class='title-row'>
                    <h3>📖 {clip['surah_name']} ({clip['ayah_range']})</h3>
                    {done_badge}
                </div>
                <p class='meta'>🎙️ {clip['style']} • ⏱️ {clip['duration']} ثانية</p>
                <textarea id='cap-{clip["id"]}' readonly rows='4'>{clip['caption']}</textarea>
                <button class='btn tiktok-app' onclick="shareToTikTokApp(this, '{filename}', 'cap-{clip["id"]}')">📲 نشر في تطبيق تيك توك (ريلز)</button>
                <div class='actions'>
                    <a class='btn download' href='/download/{filename}' download='{filename}'>📥 تنزيل</a>
                    <button class='btn copy' onclick="copyCap(this, 'cap-{clip["id"]}')">📋 نسخ الوصف</button>
                </div>
                <div class='actions'>
                    <button class='btn done' onclick="decide('{clip['id']}', 'done')">✅ تم النشر</button>
                    <button class='btn reject' onclick="decide('{clip['id']}', 'delete')">🗑️ حذف</button>
                </div>
            </div>
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>تلاوات المنشاوي — الهاتف</title>
<style>
    body {{ font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 14px; }}
    .header {{ max-width: 900px; margin: 0 auto 16px; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; background: #1e293b; padding: 14px 18px; border-radius: 14px; }}
    h1 {{ margin: 0; font-size: 1.15rem; }}
    .gen-btn {{ background: #2563eb; color: white; border: none; padding: 10px 16px; border-radius: 10px; font-size: 0.95rem; font-weight: bold; cursor: pointer; }}
    .gen-btn:disabled {{ opacity: 0.6; }}
    .banner {{ max-width: 900px; margin: 0 auto 16px; padding: 12px 16px; border-radius: 10px; text-align: center; font-weight: bold; }}
    .banner.info {{ background: rgba(37, 99, 235, 0.2); color: #93c5fd; border: 1px solid #2563eb; }}
    .banner.err {{ background: rgba(220, 38, 38, 0.2); color: #fca5a5; border: 1px solid #dc2626; }}
    .grid {{ max-width: 900px; margin: 0 auto; display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 16px; }}
    .card {{ background: #1e293b; border-radius: 14px; overflow: hidden; border: 1px solid #334155; display: flex; flex-direction: column; }}
    .video-wrap {{ background: #000; display: flex; justify-content: center; }}
    video {{ width: 100%; max-height: 400px; object-fit: contain; }}
    .info {{ padding: 14px; display: flex; flex-direction: column; gap: 9px; flex: 1; }}
    .title-row {{ display: flex; justify-content: space-between; align-items: center; gap: 8px; }}
    h3 {{ margin: 0; font-size: 1.05rem; }}
    .done-tag {{ background: rgba(22, 163, 74, 0.2); color: #4ade80; padding: 3px 8px; border-radius: 6px; font-size: 0.8rem; font-weight: bold; }}
    .meta {{ margin: 0; color: #94a3b8; font-size: 0.85rem; }}
    textarea {{ width: 100%; box-sizing: border-box; background: #0f172a; color: #e2e8f0; border: 1px solid #334155; border-radius: 8px; padding: 8px; font-family: inherit; font-size: 0.85rem; resize: none; }}
    .actions {{ display: flex; gap: 8px; }}
    .btn {{ flex: 1; padding: 11px 8px; border: none; border-radius: 8px; font-weight: bold; font-size: 0.9rem; cursor: pointer; text-align: center; text-decoration: none; }}
    .tiktok-app {{ background: linear-gradient(90deg, #fe2c55, #25f4ee); color: #000; font-size: 0.98rem; padding: 13px; }}
    .download {{ background: #16a34a; color: white; }}
    .copy {{ background: #0284c7; color: white; }}
    .done {{ background: #334155; color: #e2e8f0; }}
    .reject {{ background: rgba(220, 38, 38, 0.2); color: #f87171; }}
    .empty {{ text-align: center; grid-column: 1 / -1; color: #94a3b8; padding: 30px; }}
</style>
</head>
<body>
    <div class="header">
        <h1>🕌 تلاوات المنشاوي</h1>
        <button class="gen-btn" id="genBtn" {"disabled" if IS_GENERATING else ""} onclick="generateNew()">🔄 توليد 5 فيديوهات جديدة</button>
    </div>
    {status_banner}
    <div class="grid">{cards_html}</div>

<script>
const wasGenerating = {"true" if IS_GENERATING else "false"};
if (wasGenerating) {{
    setInterval(async () => {{
        const r = await fetch('/status');
        const d = await r.json();
        if (!d.generating) location.reload();
    }}, 5000);
}}

function copyCap(btn, textareaId) {{
    const el = document.getElementById(textareaId);
    el.select();
    navigator.clipboard.writeText(el.value);
    const old = btn.innerText;
    btn.innerText = '✅ تم النسخ!';
    setTimeout(() => btn.innerText = old, 2000);
}}

async function shareToTikTokApp(btn, filename, textareaId) {{
    const oldText = btn.innerText;
    const caption = document.getElementById(textareaId).value;

    // 1. نسخ الوصف والهاشتاغات الخمسة تلقائياً للحافظة
    try {{ await navigator.clipboard.writeText(caption); }} catch (e) {{}}

    btn.disabled = true;
    btn.innerText = '⏳ جاري تجهيز الفيديو للتطبيق...';

    try {{
        const response = await fetch('/download/' + encodeURIComponent(filename));
        const blob = await response.blob();
        const file = new File([blob], filename, {{ type: 'video/mp4' }});

        // 2. إرسال الفيديو مباشرة لتطبيق تيك توك المثبت على الهاتف
        if (navigator.canShare && navigator.canShare({{ files: [file] }})) {{
            await navigator.share({{
                files: [file],
                text: caption
            }});
        }} else {{
            // بديل تلقائي: حفظ الفيديو بالاستوديو + فتح تطبيق تيك توك مباشرة
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = filename;
            document.body.appendChild(a);
            a.click();
            a.remove();
            setTimeout(() => {{
                window.location.href = 'snssdk1233://';
            }}, 1200);
        }}
    }} catch (err) {{
        console.log(err);
    }} finally {{
        btn.disabled = false;
        btn.innerText = oldText;
    }}
}}

async function decide(id, type) {{
    await fetch(`/action?id=${{encodeURIComponent(id)}}&type=${{type}}`, {{ method: 'POST' }});
    location.reload();
}}

async function generateNew() {{
    const btn = document.getElementById('genBtn');
    btn.disabled = true;
    await fetch('/generate', {{ method: 'POST' }});
    location.reload();
}}
</script>
</body>
</html>"""


class MobileAppHandler(BaseHTTPRequestHandler):
    def is_authenticated(self):
        cookie_header = self.headers.get("Cookie", "")
        cookie = SimpleCookie()
        cookie.load(cookie_header)
        return "pin" in cookie and cookie["pin"].value == ACCESS_PIN

    def send_html(self, html_str, status=200):
        data = html_str.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")
            return

        if not self.is_authenticated():
            self.send_html(render_login_html())
            return

        if parsed.path == "/":
            self.send_html(render_dashboard_html())

        elif parsed.path == "/status":
            payload = json.dumps({"generating": IS_GENERATING}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(payload)

        elif parsed.path.startswith("/download/"):
            filename = os.path.basename(parsed.path)
            file_path = os.path.join(OUTPUT_DIR, filename)
            if not os.path.exists(file_path):
                self.send_error(404)
                return
            file_size = os.path.getsize(file_path)
            self.send_response(200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Content-Length", str(file_size))
            self.end_headers()
            with open(file_path, "rb") as f:
                shutil.copyfileobj(f, self.wfile)

        elif parsed.path.startswith("/video/"):
            filename = os.path.basename(parsed.path)
            file_path = os.path.join(OUTPUT_DIR, filename)
            if not os.path.exists(file_path):
                self.send_error(404)
                return
            file_size = os.path.getsize(file_path)
            range_header = self.headers.get("Range")
            if range_header:
                byte_range = range_header.replace("bytes=", "").split("-")
                start = int(byte_range[0]) if byte_range[0] else 0
                end = int(byte_range[1]) if len(byte_range) > 1 and byte_range[1] else file_size - 1
                length = end - start + 1
                self.send_response(206)
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{file_size}")
                self.send_header("Content-Length", str(length))
                self.end_headers()
                with open(file_path, "rb") as f:
                    f.seek(start)
                    self.wfile.write(f.read(length))
            else:
                self.send_response(200)
                self.send_header("Content-Type", "video/mp4")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(file_size))
                self.end_headers()
                with open(file_path, "rb") as f:
                    shutil.copyfileobj(f, self.wfile)
        else:
            self.send_error(404)

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path == "/login":
            length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(length).decode("utf-8")
            params = parse_qs(body)
            pin = params.get("pin", [""])[0]
            if pin == ACCESS_PIN:
                self.send_response(302)
                self.send_header("Set-Cookie", f"pin={pin}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax")
                self.send_header("Location", "/")
                self.end_headers()
            else:
                self.send_html(render_login_html(error=True), status=401)
            return

        if not self.is_authenticated():
            self.send_error(403)
            return

        if parsed.path == "/generate":
            trigger_generation_async()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok": true}')

        elif parsed.path == "/action":
            params = parse_qs(parsed.query)
            clip_id = params.get("id", [""])[0]
            action = params.get("type", [""])[0]
            batch = load_batch()
            target = next((c for c in batch if c["id"] == clip_id), None)
            if target:
                if action == "done":
                    target["status"] = "published"
                elif action == "delete":
                    if os.path.exists(target["file_path"]):
                        os.remove(target["file_path"])
                    target["status"] = "rejected"
                save_batch(batch)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok": true}')
        else:
            self.send_error(404)

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    scheduler = BackgroundScheduler(timezone="Asia/Amman")
    scheduler.add_job(trigger_generation_async, "cron", hour=12, minute=0)
    scheduler.start()

    if not load_batch():
        trigger_generation_async()

    server = ThreadingHTTPServer(("0.0.0.0", PORT), MobileAppHandler)
    print(f"🚀 التطبيق يعمل على المنفذ {PORT}")
    server.serve_forever()