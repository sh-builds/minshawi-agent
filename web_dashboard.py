import os
import json
import shutil
import socket
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import time
import secrets
import threading
from http.cookies import SimpleCookie
from tiktok_uploader import upload_to_tiktok

BATCH_FILE = "pending_batch.json"
OUTPUT_DIR = "daily_videos"
APPROVED_DIR = "approved_videos"
PORT = 8080


def load_env():
    if os.path.exists(".env"):
        with open(".env", "r", encoding="utf-8-sig") as f:
            for line in f:
                if "=" in line and not line.lstrip().startswith("#"):
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip())


load_env()
DASH_PIN = os.getenv("DASH_PIN", "")
SESSION = secrets.token_urlsafe(32)
JOB_LOCK = threading.Lock()

LOGIN_HTML = """<!DOCTYPE html><html lang="ar" dir="rtl"><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<body style="font-family:system-ui;text-align:center;padding:60px">
<form method="post" action="/login"><h2>أدخل الرمز</h2>
<input type="password" name="pin" autofocus style="padding:12px;font-size:1.2rem">
<button style="padding:12px 20px;font-size:1.2rem">دخول</button></form></body></html>"""

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(APPROVED_DIR, exist_ok=True)


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def load_batch():
    if os.path.exists(BATCH_FILE):
        with open(BATCH_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_batch(batch):
    with open(BATCH_FILE, "w", encoding="utf-8") as f:
        json.dump(batch, f, ensure_ascii=False, indent=2)


def publish_video_hook(clip):
    """رفع الفيديو تلقائياً على تيك توك عند الموافقة"""
    src_path = clip["file_path"]
    print(f"⏳ جاري رفع الفيديو على تيك توك: {clip['surah_name']} ({clip['ayah_range']})...")
    upload_to_tiktok(src_path, clip["caption"])
    if os.path.exists(src_path):
        dest_path = os.path.join(APPROVED_DIR, os.path.basename(src_path))
        shutil.copy2(src_path, dest_path)
    print(f"🚀 تم النشر على تيك توك بنجاح: {clip['surah_name']} ({clip['ayah_range']})")


def render_html():
    batch = load_batch()
    cards_html = ""

    if not batch:
        cards_html = "<p class='empty'>لا توجد فيديوهات حالياً. اضغط على زر (توليد 5 فيديوهات جديدة) بالأعلى.</p>"

    for clip in batch:
        filename = os.path.basename(clip["file_path"])
        status = clip.get("status", "pending")
        video_exists = os.path.exists(clip["file_path"])

        if status == "published":
            actions_html = "<div class='badge approved'>✅ تم النشر على تيك توك</div>"
        elif status == "approved":
            # الفيديوهات المعتمدة من النسخة القديمة تصبح جاهزة للرفع الفوري على تيك توك
            actions_html = f"""
            <div class='actions'>
                <button class='btn approve' onclick="decide(this, '{clip['id']}', 'approve')">🚀 نشر على تيك توك الآن</button>
                <button class='btn reject' onclick="decide(this, '{clip['id']}', 'reject')">❌ حذف</button>
            </div>
            """
        elif status == "rejected":
            actions_html = "<div class='badge rejected'>❌ تم الرفض والحذف</div>"
        else:
            actions_html = f"""
            <div class='actions'>
                <button class='btn approve' onclick="decide(this, '{clip['id']}', 'approve')">✅ موافقة ونشر</button>
                <button class='btn reject' onclick="decide(this, '{clip['id']}', 'reject')">❌ رفض وحذف</button>
            </div>
            """

        player_html = (
            f"<video controls preload='metadata' src='/video/{filename}'></video>"
            if video_exists and status != "rejected"
            else "<div class='no-video'>تم حذف ملف الفيديو</div>"
        )

        cards_html += f"""
        <div class='card' id='card-{clip["id"]}'>
            <div class='video-wrap'>{player_html}</div>
            <div class='info'>
                <h3>📖 {clip['surah_name']} ({clip['ayah_range']})</h3>
                <p class='meta'>🎙️ {clip['style']} • ⏱️ {clip['duration']} ثانية</p>
                <textarea readonly rows='4'>{clip['caption']}</textarea>
                {actions_html}
            </div>
        </div>
        """

    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>إدارة تلاوات المنشاوي</title>
<style>
    body {{ font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #f8fafc; margin: 0; padding: 20px; }}
    .header {{ max-width: 1100px; margin: 0 auto 24px; display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px; background: #1e293b; padding: 18px 24px; border-radius: 14px; }}
    h1 {{ margin: 0; font-size: 1.3rem; }}
    .gen-btn {{ background: #2563eb; color: white; border: none; padding: 12px 20px; border-radius: 10px; font-size: 1rem; font-weight: bold; cursor: pointer; }}
    .gen-btn:disabled, .btn:disabled {{ opacity: 0.6; cursor: wait; }}
    .grid {{ max-width: 1100px; margin: 0 auto; display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 20px; }}
    .card {{ background: #1e293b; border-radius: 14px; overflow: hidden; border: 1px solid #334155; display: flex; flex-direction: column; }}
    .video-wrap {{ background: #000; display: flex; justify-content: center; }}
    video {{ width: 100%; max-height: 440px; object-fit: contain; }}
    .no-video {{ height: 200px; display: flex; align-items: center; justify-content: center; color: #94a3b8; }}
    .info {{ padding: 16px; display: flex; flex-direction: column; gap: 10px; flex: 1; }}
    h3 {{ margin: 0; font-size: 1.1rem; }}
    .meta {{ margin: 0; color: #94a3b8; font-size: 0.9rem; }}
    textarea {{ width: 100%; box-sizing: border-box; background: #0f172a; color: #e2e8f0; border: 1px solid #334155; border-radius: 8px; padding: 8px; font-family: inherit; font-size: 0.85rem; resize: none; }}
    .actions {{ display: flex; gap: 10px; margin-top: auto; }}
    .btn {{ flex: 1; padding: 11px; border: none; border-radius: 8px; font-weight: bold; font-size: 0.95rem; cursor: pointer; }}
    .approve {{ background: #16a34a; color: white; }}
    .reject {{ background: #dc2626; color: white; }}
    .badge {{ text-align: center; padding: 10px; border-radius: 8px; font-weight: bold; margin-top: auto; }}
    .badge.approved {{ background: rgba(22, 163, 74, 0.2); color: #4ade80; }}
    .badge.rejected {{ background: rgba(220, 38, 38, 0.2); color: #f87171; }}
    .empty {{ text-align: center; grid-column: 1 / -1; color: #94a3b8; padding: 40px; }}
</style>
</head>
<body>
    <div class="header">
        <h1>🕌 لوحة الموافقة اليومية — تلاوات المنشاوي</h1>
        <button class="gen-btn" id="genBtn" onclick="generateNew()">🔄 توليد 5 فيديوهات جديدة</button>
    </div>
    <div class="grid">{cards_html}</div>

<script>
async function decide(btn, id, type) {{
    const parent = btn.parentElement;
    parent.querySelectorAll('button').forEach(b => b.disabled = true);
    if (type === 'approve') btn.innerText = '⏳ جاري الرفع على تيك توك...';

    const res = await fetch(`/action?id=${{encodeURIComponent(id)}}&type=${{type}}`, {{ method: 'POST' }});
    if (res.ok) {{
        location.reload();
    }} else {{
        const data = await res.json().catch(() => ({{}}));
        alert('تعذر النشر: ' + (data.error || 'حدث خطأ غير متوقع'));
        location.reload();
    }}
}}
async function generateNew() {{
    const btn = document.getElementById('genBtn');
    btn.disabled = true;
    btn.innerText = '⏳ جاري حذف السابقة وتوليد 5 جديدة (~دقيقتين)...';
    const res = await fetch('/generate', {{ method: 'POST' }});
    if (res.ok) location.reload();
    else {{ alert('حدث خطأ أثناء التوليد'); btn.disabled = false; }}
}}
</script>
</body>
</html>"""


class DashboardHandler(BaseHTTPRequestHandler):
    def authed(self):
        c = SimpleCookie(self.headers.get("Cookie", ""))
        return "s" in c and secrets.compare_digest(c["s"].value.encode(), SESSION.encode())

    def send_login(self):
        body = LOGIN_HTML.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if not self.authed():
            self.send_login()
            return
        if parsed.path == "/":
            html = render_html().encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(html)))
            self.end_headers()
            self.wfile.write(html)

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
            n = min(int(self.headers.get("Content-Length", 0)), 1000)
            pin = parse_qs(self.rfile.read(n).decode()).get("pin", [""])[0]
            ok = secrets.compare_digest(pin.encode(), DASH_PIN.encode())
            if not ok:
                time.sleep(2)
            self.send_response(303)
            if ok:
                self.send_header("Set-Cookie", f"s={SESSION}; HttpOnly; SameSite=Strict; Path=/")
            self.send_header("Location", "/")
            self.end_headers()
            return
        if not self.authed():
            self.send_error(401)
            return
        if not JOB_LOCK.acquire(blocking=False):
            self.send_response(409)
            self.end_headers()
            self.wfile.write('{"error": "في عملية شغالة، استنى"}'.encode("utf-8"))
            return
        try:
            self.handle_job(parsed)
        finally:
            JOB_LOCK.release()

    def handle_job(self, parsed):
        if parsed.path == "/action":
            params = parse_qs(parsed.query)
            clip_id = params.get("id", [""])[0]
            action = params.get("type", [""])[0]

            batch = load_batch()
            target = next((c for c in batch if c["id"] == clip_id), None)
            try:
                if target:
                    if action == "approve":
                        publish_video_hook(target)
                        target["status"] = "published"
                    elif action == "reject":
                        if os.path.exists(target["file_path"]):
                            os.remove(target["file_path"])
                        target["status"] = "rejected"
                    save_batch(batch)

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"ok": true}')
            except Exception as e:
                print(f"❌ خطأ أثناء النشر: {e}")
                err_payload = json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False).encode("utf-8")
                self.send_response(500)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(err_payload)

        elif parsed.path == "/generate":
            import daily_agent
            daily_agent.run_daily_batch()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok": true}')
        else:
            self.send_error(404)

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    if len(DASH_PIN) < 6:
        raise SystemExit("حط DASH_PIN (6 خانات أو أكثر) في ملف .env")
    local_ip = get_local_ip()
    server = ThreadingHTTPServer(("0.0.0.0", PORT), DashboardHandler)
    print(f"🌐 لوحة الموافقة تعمل الآن!")
    print(f"💻 افتح على الكمبيوتر: http://localhost:{PORT}")
    print(f"📱 أو افتح من تلفونك (نفس الواي فاي): http://{local_ip}:{PORT}")
    server.serve_forever()