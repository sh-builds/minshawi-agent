import os
import sys
import time
import re
import shutil
from playwright.sync_api import sync_playwright

PROFILE_DIR = os.path.abspath("tiktok_profile")


def find_chrome_executable():
    """البحث عن متصفح Google Chrome الرسمي من سجل ويندوز والمسارات الشائعة"""
    if os.name == "nt":
        import winreg
        reg_paths = [
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"),
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"),
        ]
        for hive, subkey in reg_paths:
            try:
                with winreg.OpenKey(hive, subkey) as key:
                    val, _ = winreg.QueryValueEx(key, "")
                    if val and os.path.exists(val):
                        return val
            except OSError:
                pass

    possible_paths = [
        os.path.join(os.environ.get("PROGRAMFILES", ""), "Google", "Chrome", "Application", "chrome.exe"),
        os.path.join(os.environ.get("PROGRAMFILES(X86)", ""), "Google", "Chrome", "Application", "chrome.exe"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Google", "Chrome", "Application", "chrome.exe"),
    ]
    for path in possible_paths:
        if path and os.path.exists(path):
            return path
    return None


def launch_browser_context(p):
    """تشغيل Google Chrome الرسمي مع السماح بإضافات الـ VPN"""
    chrome_exe = find_chrome_executable()
    launch_kwargs = {
        "user_data_dir": PROFILE_DIR,
        "headless": False,
        "viewport": {"width": 1280, "height": 850},
        "ignore_default_args": ["--disable-extensions", "--enable-automation"],
        "args": ["--disable-blink-features=AutomationControlled"],
    }
    if chrome_exe:
        launch_kwargs["executable_path"] = chrome_exe

    return p.chromium.launch_persistent_context(**launch_kwargs)


def login_once():
    """إعداد المتصفح وتفعيل الـ VPN وتسجيل الدخول إلى تيك توك مرة واحدة"""
    # لا نمسح البروفايل ولا ننسخ بروفايل Chrome الأصلي (فيه كلمات سرك كلها)
    os.makedirs(PROFILE_DIR, exist_ok=True)

    print("\n1️⃣ شغّل إضافة الـ VPN من أعلى يمين المتصفح.")
    print("2️⃣ افتح https://www.tiktok.com وتأكد أن حسابك مسجل دخول.")
    print("3️⃣ أغلق نافذة المتصفح بالكامل لحفظ الجلسة.\n")

    with sync_playwright() as p:
        context = launch_browser_context(p)
        page = context.pages[0] if context.pages else context.new_page()
        page.goto("https://www.tiktok.com")
        try:
            page.wait_for_event("close", timeout=0)
        except Exception:
            pass
        context.close()
    print("✅ تم حفظ الجلسة بنجاح!")


def upload_to_tiktok(video_path, caption):
    """رفع الفيديو ونشره تلقائياً عبر TikTok Studio مع التأكد من اكتمال الرفع"""
    abs_video = os.path.abspath(video_path)
    if not os.path.exists(abs_video):
        raise FileNotFoundError(f"ملف الفيديو غير موجود: {abs_video}")

    if not os.path.exists(PROFILE_DIR):
        raise RuntimeError("يجب إعداد المتصفح أولاً بتشغيل: python tiktok_uploader.py --login")

    with sync_playwright() as p:
        context = launch_browser_context(p)
        page = context.pages[0] if context.pages else context.new_page()

        try:
            print("⏳ جاري فتح TikTok Studio...")
            time.sleep(5)

            opened = False
            for attempt in range(3):
                try:
                    page.goto("https://www.tiktok.com/tiktokstudio/upload", wait_until="domcontentloaded", timeout=45000)
                    opened = True
                    break
                except Exception:
                    print(f"🔄 إعادة محاولة الاتصال بتيك توك ({attempt + 1}/3)...")
                    time.sleep(5)

            if not opened:
                raise RuntimeError("تيك توك محجوب ولم يفتح — شغّل VPN على الويندوز نفسه (مثل Cloudflare WARP) أو فعّل الاتصال التلقائي في إضافة الـ VPN.")

            time.sleep(4)
            if "/login" in page.url:
                raise RuntimeError("انتهت جلسة تيك توك. أعد تشغيل أمر --login وسجّل دخولك مجدداً.")

            # إغلاق أي نافذة ترحيبية منبثقة إن وجدت
            page.keyboard.press("Escape")

            # 1. رفع ملف الفيديو
            print("📤 جاري اختيار ملف الفيديو للرفع...")
            file_input = page.locator('input[type="file"]').first
            file_input.wait_for(state="attached", timeout=40000)
            file_input.set_input_files(abs_video)

            # 2. انتظار ظهور محرر الوصف وكتابة النص والهاشتاغات
            caption_box = page.locator('[contenteditable="true"]').first
            caption_box.wait_for(state="visible", timeout=90000)
            time.sleep(3)

            caption_box.click()
            page.keyboard.press("Control+A")
            page.keyboard.press("Backspace")
            page.keyboard.insert_text(caption)
            print("✍️ تم كتابة الوصف والهاشتاغات.")
            time.sleep(2)

            # 3. الانتظار حتى يكتمل رفع الفيديو 100% ويتفعّل زر النشر الفعلي
            post_btn = page.locator('button[data-e2e="post_video_button"], button:has-text("Post"), button:has-text("نشر")').last
            post_btn.scroll_into_view_if_needed()

            print("⏳ بانتظار اكتمال معالجة الفيديو وتفعيل زر النشر...")
            ready_to_post = False
            # ننتظر حتى يختفي عداد الرفع (23MB/38MB) ويتفعّل الزر، لحد 15 دقيقة
            progress = page.get_by_text(re.compile(r"\d+(\.\d+)?\s*MB\s*/\s*\d+(\.\d+)?\s*MB"))
            deadline = time.time() + 900
            time.sleep(5)
            while time.time() < deadline:
                uploading = progress.count() > 0 and progress.first.is_visible()
                aria_disabled = post_btn.get_attribute("aria-disabled")
                if not uploading and post_btn.is_enabled() and aria_disabled != "true":
                    ready_to_post = True
                    break
                time.sleep(1)

            if not ready_to_post:
                raise RuntimeError("تأخر تفعيل زر النشر — تحقق من سرعة الإنترنت أو الـ VPN.")

            time.sleep(2)
            post_btn.click()
            print("🖱️ تم الضغط على زر النشر...")

            # 4. التعامل مع نافذة التأكيد المنبثقة (إن ظهرت)
            time.sleep(3)
            confirm_btn = page.locator('button:has-text("Post now"), button:has-text("Continue"), button:has-text("نشر الآن"), button:has-text("متابعة")').first
            if confirm_btn.is_visible():
                confirm_btn.click()
                print("🖱️ تم تأكيد النشر من النافذة المنبثقة.")

            # 5. الانتظار حتى ينتقل تيك توك لصفحة إدارة المحتوى تأكيداً لنجاح النشر
            confirmed = False
            for _ in range(60):
                if "/content" in page.url or page.locator('text="Your video has been uploaded"').is_visible() or page.locator('text="Manage your posts"').is_visible():
                    confirmed = True
                    break
                time.sleep(1)

            if not confirmed:
                raise RuntimeError("ما وصل تأكيد النشر — افحص حسابك قبل ما تعيد المحاولة.")

            time.sleep(3)
            print("✅ تم نشر الفيديو على تيك توك بنجاح!")

        except Exception as e:
            try:
                page.screenshot(path="upload_error.png")
                print("📸 تم حفظ لقطة شاشة للخطأ في: upload_error.png")
            except Exception:
                pass
            time.sleep(5)
            raise e
        finally:
            context.close()


if __name__ == "__main__":
    if "--login" in sys.argv:
        login_once()
    else:
        print("لتسجيل الدخول أول مرة شغّل: python tiktok_uploader.py --login")