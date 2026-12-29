import os
import re
import sys
import json
import time
import base64
import random
import shutil
import textwrap
import subprocess
import requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter, features

try:
    sys.stdout.reconfigure(line_buffering=True)
except Exception:
    pass

PIXABAY_API_KEY = os.getenv("PIXABAY_API_KEY", "")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_REPO = os.getenv("GITHUB_REPO", "")

DAILY_LIMIT = 5
BG_SLOW_FACTOR = 1.18     # تبطيء هادئ لحركة الطبيعة (حوالي 85% من السرعة الأصلية)
BG_XFADE_SEC = 2.0        # مدة التلاشي الناعم بين كل مشهد طبيعي والذي يليه
INTER_AYAH_GAP = 0.0      # لا نضيف صمتاً مصطنعاً بين الآيات؛ يبقى الوقف الأصلي داخل تسجيل القارئ كما هو
MAX_STORY_SEC = 58.0      # سقف صارم يناسب ستوري واحد كامل (أقل من 60 ثانية)
MAX_MUSHAF_ASPECT = 0.72  # الحد الأقصى لنسبة ارتفاع صورة الآية إلى عرضها (لمنع الآيات العملاقة)

WATERMARK_TEXT = ""
WORK_DIR = "temp_build"
OUTPUT_DIR = "daily_videos"
HISTORY_FILE = "history.json"
BATCH_FILE = "pending_batch.json"
BASMALA_REVIEW_FILE = "basmala_review_queue.json"

# ملفات موثّق أنها لا تطابق الآية المسماة في بعض مجموعات EveryAyah.
# لا نستخدمها ولا نقفز فوقها: يتوقف مسار القارئ عندها حتى تُراجع ويُعتمد بديل صحيح.
KNOWN_WRONG_AYAH_FILES = {
    ("minshawi_mujawwad", 16, 73): "ملف 016073 موثّق أنه يحتوي 16:72 قبل 16:73.",
    ("minshawi_mujawwad", 26, 207): "ملف 026207 موثّق أنه يرجع إلى 26:206 قبل 26:207.",
}

BATCH_UPLOADERS = set()

# القيمة = ثانية نهاية البسملة داخل ملف الآية الأولى، و 0.0 = تأكدنا أن الملف يبدأ بالآية مباشرة
# أي سورة تبدأ بالآية 1 (غير الفاتحة والتوبة) وليست مسجلة هنا تُرفض تلقائياً دون تخمين
BASMALA_SPLIT = {
    ("minshawi_mujawwad", 93): 0.0,
    ("minshawi_mujawwad", 94): 0.0,
    ("minshawi_mujawwad", 95): 0.0,
    ("minshawi_mujawwad", 97): 0.0,
    ("minshawi_mujawwad", 103): 0.0,
    ("minshawi_mujawwad", 112): 0.0,
    ("abdulbasit_mujawwad", 82): 0.0,
    ("abdulbasit_mujawwad", 93): 0.0,
    ("abdulbasit_mujawwad", 94): 0.0,
    ("abdulbasit_mujawwad", 95): 0.0,
    ("abdulbasit_mujawwad", 97): 0.0,
    ("abdulbasit_mujawwad", 99): 0.0,
    ("abdulbasit_mujawwad", 103): 0.0,
    ("abdulbasit_murattal", 55): 0.0,
    ("husary_murattal", 67): 0.0,
    ("husary_murattal", 87): 0.0,
    ("husary_murattal", 94): 0.0,
    ("husary_murattal", 95): 0.0,
    ("husary_mujawwad", 103): 0.0,
    ("husary_mujawwad", 112): 0.0,
    ("dosari", 19): 0.0,
    ("dosari", 20): 0.0,
    ("dosari", 67): 0.0,
    ("dosari", 99): 0.0,
    ("dosari", 112): 0.0,
    ("dosari", 113): 0.0,
    ("dosari", 114): 0.0,
    ("qatami", 91): 0.0,
    ("qatami", 93): 0.0,
    ("qatami", 94): 0.0,
    ("qatami", 95): 0.0,
    ("qatami", 99): 0.0,
    ("qatami", 109): 0.0,
}

# البصمة الصوتية والإخراجية المخصصة لكل قارئ (جميعها بسقف 58 ثانية للستوري الواحد)
RECITER_PROFILES = {
    "minshawi_mujawwad": {
        "reciter_id": "minshawi",
        "reciter_name": "الشيخ محمد صديق المنشاوي",
        "short_name": "المنشاوي",
        "url": "https://everyayah.com/data/Minshawy_Mujawwad_192kbps",
        "min_sec": 16.0,
        "max_sec": MAX_STORY_SEC,
        "pad_sec": 1.2,
        "echo": "aecho=0.85:0.90:55:0.22",
        "hashtags": ["#قرآن", "#المنشاوي", "#المنشاوي_مجود", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "minshawi_murattal": {
        "reciter_id": "minshawi",
        "reciter_name": "الشيخ محمد صديق المنشاوي",
        "short_name": "المنشاوي",
        "url": "https://everyayah.com/data/Minshawy_Murattal_128kbps",
        "min_sec": 16.0,
        "max_sec": MAX_STORY_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.85:0.90:50:0.20",
        "hashtags": ["#قرآن", "#المنشاوي", "#تلاوات_خاشعة", "#راحة_نفسية", "#القرآن_الكريم"]
    },
    "abdulbasit_mujawwad": {
        "reciter_id": "abdulbasit",
        "reciter_name": "الشيخ عبد الباسط عبد الصمد",
        "short_name": "عبد الباسط",
        "url": "https://everyayah.com/data/Abdul_Basit_Mujawwad_128kbps",
        "min_sec": 16.0,
        "max_sec": MAX_STORY_SEC,
        "pad_sec": 1.2,
        "echo": "aecho=0.88:0.92:45:0.14",
        "hashtags": ["#قرآن", "#عبدالباسط_عبدالصمد", "#تلاوات_خاشعة", "#حنجرة_ذهبية", "#القرآن_الكريم"]
    },
    "abdulbasit_murattal": {
        "reciter_id": "abdulbasit",
        "reciter_name": "الشيخ عبد الباسط عبد الصمد",
        "short_name": "عبد الباسط",
        "url": "https://everyayah.com/data/Abdul_Basit_Murattal_192kbps",
        "min_sec": 16.0,
        "max_sec": MAX_STORY_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.88:0.92:45:0.15",
        "hashtags": ["#قرآن", "#عبدالباسط_عبدالصمد", "#تلاوات_خاشعة", "#القرآن_الكريم", "#سكينة"]
    },
    "husary_mujawwad": {
        "reciter_id": "husary",
        "reciter_name": "الشيخ محمود خليل الحصري",
        "short_name": "الحصري",
        "url": "https://everyayah.com/data/Husary_128kbps_Mujawwad",
        "min_sec": 16.0,
        "max_sec": MAX_STORY_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.88:0.92:42:0.13",
        "hashtags": ["#قرآن", "#الحصري", "#محمود_خليل_الحصري", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "husary_murattal": {
        "reciter_id": "husary",
        "reciter_name": "الشيخ محمود خليل الحصري",
        "short_name": "الحصري",
        "url": "https://everyayah.com/data/Husary_128kbps",
        "min_sec": 16.0,
        "max_sec": MAX_STORY_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.88:0.92:40:0.13",
        "hashtags": ["#قرآن", "#الحصري", "#محمود_خليل_الحصري", "#تلاوة_هادئة", "#القرآن_الكريم"]
    },
    "dosari": {
        "reciter_id": "dosari",
        "reciter_name": "الشيخ ياسر الدوسري",
        "short_name": "الدوسري",
        "url": "https://everyayah.com/data/Yasser_Ad-Dussary_128kbps",
        "min_sec": 16.0,
        "max_sec": MAX_STORY_SEC,
        "pad_sec": 1.2,
        "echo": "aecho=0.84:0.88:62:0.24",
        "hashtags": ["#قرآن", "#ياسر_الدوسري", "#الشيخ_ياسر_الدوسري", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "qatami": {
        "reciter_id": "qatami",
        "reciter_name": "الشيخ ناصر القطامي",
        "short_name": "القطامي",
        "url": "https://everyayah.com/data/Nasser_Alqatami_128kbps",
        "min_sec": 16.0,
        "max_sec": MAX_STORY_SEC,
        "pad_sec": 1.2,
        "echo": "aecho=0.85:0.90:58:0.22",
        "hashtags": ["#قرآن", "#ناصر_القطامي", "#الشيخ_ناصر_القطامي", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    }
}

# جدول مستقل لكل مصدر تلاوة؛ المنشاوي المجوّد والمرتّل مساران منفصلان.
# تدوير هذه القائمة يومياً يمنع إهمال المصادر التي تتجاوز DAILY_LIMIT.
PROFILE_SCHEDULE = list(RECITER_PROFILES.keys())

# لا توجد قائمة مقاطع ثابتة: الإنتاج يبدأ من موضع التقدم المحفوظ ويمر على الآيات بالترتيب.
BG_QUERIES = [
    "aerial clouds timelapse",
    "ocean waves aerial",
    "starry night sky timelapse",
    "raindrops on leaves",
    "misty forest fog",
    "waterfall slow motion",
    "sunset clouds sky",
    "snowfall winter trees",
    "desert sand dunes wind",
    "mountain peaks clouds",
    "calm river forest",
    "milky way stars night",
    "aurora borealis night sky",
    "autumn leaves falling forest",
    "thunderstorm lightning clouds"
]

REQUIRED_NATURE_TAGS = {
    "nature", "landscape", "sky", "clouds", "cloud", "ocean", "sea", "wave", "waves",
    "water", "waterfall", "river", "lake", "stream", "forest", "trees", "tree", "woods",
    "mountain", "mountains", "hill", "hills", "rain", "raindrops", "snow", "snowfall",
    "ice", "stars", "starry", "night", "moon", "moonlight", "sunset", "sunrise",
    "dawn", "dusk", "desert", "dunes", "sand", "fog", "mist", "meadow", "valley",
    "aurora", "milky", "galaxy", "cosmos", "leaves", "flowers", "flower", "field"
}

EXCLUDED_BG_TAGS = {
    "woman", "women", "girl", "girls", "man", "men", "male", "female", "people", "person",
    "human", "humans", "couple", "crowd", "face", "portrait", "selfie", "model", "fashion",
    "dancer", "dancing", "yoga", "meditation", "fitness", "workout", "sport", "sports",
    "athlete", "child", "children", "kid", "kids", "baby", "family", "friends", "tourist",
    "tourism", "travel", "traveler", "traveller", "adventure", "explorer", "hiking", "hiker",
    "hike", "backpack", "backpacking", "camping", "camper", "tent", "climbing", "climber",
    "mountaineering", "walking", "walk", "running", "runner", "jogging", "cycling", "cyclist",
    "biking", "surfing", "surfer", "swimming", "swimmer", "diving", "diver", "kayak",
    "kayaking", "canoe", "boat", "sailing", "ship", "yacht", "fishing", "fisherman",
    "silhouette", "shadow", "hand", "hands", "finger", "arm", "arms", "shoulder", "back",
    "chest", "torso", "shirtless", "barefoot", "foot", "feet", "leg", "legs", "body", "head",
    "hair", "eye", "eyes", "guy", "guys", "boy", "boys", "lady", "ladies", "adult", "youth",
    "teen", "party", "wedding", "bikini", "swimwear", "beachgoer", "sunbathing", "alcohol",
    "wine", "beer", "car", "cars", "vehicle", "road", "highway", "street", "traffic",
    "city", "urban", "building", "buildings", "skyscraper", "house", "village", "town",
    "bridge", "tower", "church", "animal", "animals", "wildlife", "dog", "cat", "horse",
    "bird", "birds", "fish"
}

os.makedirs(OUTPUT_DIR, exist_ok=True)


def strip_arabic_diacritics(text):
    """يزيل حركات التشكيل ويستبدل ألف الوصل (ٱ) بألف عادية لتوافق خط Tajawal."""
    cleaned = (text or "").replace("ٱ", "ا")
    return re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED]", "", cleaned).strip()


def detect_basmala_split(surah, profile_key):
    """يرجع ثانية نهاية البسملة أو 0.0 إذا تأكد خلو الملف منها، أو None لرفض المقطع غير الموثّق."""
    if surah in (1, 9):
        return 0.0
    return BASMALA_SPLIT.get((profile_key, surah))


def save_basmala_review(profile_key, surah):
    """يسجل موضع بسملة غير موثق للمراجعة ولا يخترع توقيتاً."""
    item = {
        "profile_key": profile_key,
        "reciter_name": RECITER_PROFILES[profile_key]["reciter_name"],
        "surah": int(surah),
        "audio_url": f"{RECITER_PROFILES[profile_key]['url']}/{surah:03d}001.mp3",
        "status": "needs_manual_verification",
    }
    queue = []
    if os.path.exists(BASMALA_REVIEW_FILE):
        try:
            with open(BASMALA_REVIEW_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, list):
                queue = loaded
        except Exception:
            # لا نستبدل ملف مراجعة تالفاً بصمت.
            raise RuntimeError(f"ملف {BASMALA_REVIEW_FILE} تالف؛ أصلحه يدوياً قبل متابعة التحقق.")
    identity = (item["profile_key"], item["surah"])
    if not any((x.get("profile_key"), x.get("surah")) == identity for x in queue if isinstance(x, dict)):
        queue.append(item)
    temp_path = BASMALA_REVIEW_FILE + ".tmp"
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(queue, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp_path, BASMALA_REVIEW_FILE)


def normalize_history(data):
    """يتحقق من سجل الاستخدام ويحافظ على موضع كل مصدر تلاوة ودورته."""
    if not isinstance(data, dict):
        raise RuntimeError("ملف history.json غير صالح: الجذر يجب أن يكون كائناً JSON.")

    normalized = {}
    for key in ("used_ayahs", "used_video_ids"):
        value = data.get(key, [])
        if not isinstance(value, list):
            raise RuntimeError(f"ملف history.json غير صالح: {key} يجب أن تكون قائمة.")
        normalized[key] = value

    progress = data.get("profile_progress", {})
    if not isinstance(progress, dict):
        raise RuntimeError("ملف history.json غير صالح: profile_progress يجب أن يكون كائناً.")

    normalized_progress = {}
    for profile_key in RECITER_PROFILES:
        item = progress.get(profile_key, {})
        if not isinstance(item, dict):
            raise RuntimeError(f"موضع التقدم غير صالح للمصدر {profile_key}.")
        try:
            surah = int(item.get("surah", 1))
            ayah = int(item.get("ayah", 1))
            cycle = int(item.get("cycle", 1))
            completed_cycles = int(item.get("completed_cycles", max(0, cycle - 1)))
        except (TypeError, ValueError) as exc:
            raise RuntimeError(f"موضع التقدم غير صالح للمصدر {profile_key}.") from exc
        if surah < 1 or surah > 114 or ayah < 1 or cycle < 1 or completed_cycles < 0:
            raise RuntimeError(f"قيم موضع التقدم خارج الحدود للمصدر {profile_key}.")
        normalized_progress[profile_key] = {
            "surah": surah,
            "ayah": ayah,
            "cycle": cycle,
            "completed_cycles": completed_cycles,
        }

    try:
        scheduler_index = int(data.get("scheduler_index", 0))
    except (TypeError, ValueError) as exc:
        raise RuntimeError("scheduler_index في history.json غير صالح.") from exc
    if scheduler_index < 0:
        raise RuntimeError("scheduler_index لا يمكن أن يكون سالباً.")

    normalized["profile_progress"] = normalized_progress
    normalized["scheduler_index"] = scheduler_index % max(1, len(PROFILE_SCHEDULE))
    return normalized

def read_local_history():
    if not os.path.exists(HISTORY_FILE):
        return normalize_history({"used_ayahs": [], "used_video_ids": []})
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return normalize_history(json.load(f))
    except Exception as e:
        raise RuntimeError(f"تعذرت قراءة سجل الاستخدام المحلي؛ تم الإيقاف لمنع تكرار المقاطع: {e}") from e


def load_history():
    if GITHUB_TOKEN and GITHUB_REPO:
        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{HISTORY_FILE}"
        headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
        try:
            r = requests.get(url, headers=headers, timeout=15)
            if r.status_code == 200:
                content = base64.b64decode(r.json()["content"]).decode("utf-8")
                data = normalize_history(json.loads(content))
                # خزّن نسخة GitHub محلياً بطريقة ذرية حتى لا يفسد السجل إذا انقطع التشغيل.
                downloaded_tmp = HISTORY_FILE + ".download.tmp"
                with open(downloaded_tmp, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(downloaded_tmp, HISTORY_FILE)
                return data
            if r.status_code == 404:
                # لا تتجاهل السجل المحلي إذا لم يُنشأ الملف على GitHub بعد.
                return read_local_history()
            r.raise_for_status()
        except Exception as e:
            if os.path.exists(HISTORY_FILE):
                print(f"⚠️ تعذر جلب history.json من GitHub، سيتم استخدام النسخة المحلية: {e}")
                return read_local_history()
            raise RuntimeError(f"فشل جلب history.json من GitHub ولا توجد نسخة محلية؛ تم الإيقاف لحماية السجل: {e}") from e

    return read_local_history()


def save_history(history):
    """يحفظ السجل محلياً بطريقة ذرية أولاً، ثم يحاول مزامنته مع GitHub."""
    history = normalize_history(history)
    temp_history_path = HISTORY_FILE + ".tmp"
    with open(temp_history_path, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp_history_path, HISTORY_FILE)

    if GITHUB_TOKEN and GITHUB_REPO:
        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{HISTORY_FILE}"
        headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
        encoded = base64.b64encode(json.dumps(history, ensure_ascii=False, indent=2).encode("utf-8")).decode("utf-8")

        for attempt in range(3):
            try:
                get_res = requests.get(url, headers=headers, timeout=15)
                if get_res.status_code not in (200, 404):
                    time.sleep(1.0)
                    continue
                sha = get_res.json().get("sha") if get_res.status_code == 200 else None
                payload = {"message": "Update history.json", "content": encoded}
                if sha:
                    payload["sha"] = sha
                put_res = requests.put(url, headers=headers, json=payload, timeout=15)
                if put_res.ok:
                    return
                time.sleep(1.0)
            except Exception:
                time.sleep(1.0)
        raise RuntimeError(
            "تعذرت مزامنة history.json مع GitHub بعد 3 محاولات. "
            "تم حفظ النسخة المحلية، لكن أُوقف الإنتاج لمنع فقدان موضع التقدم عند انتهاء بيئة التشغيل."
        )


def run_ffmpeg(cmd):
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    except subprocess.CalledProcessError as e:
        err_tail = (e.stderr or "")[-600:]
        raise RuntimeError(f"فشل أمر FFmpeg:\n{err_tail}")


def get_media_duration(file_path):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", file_path
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
    return float(result.stdout.strip())


def validate_rendered_video(file_path, expected_duration):
    """يتحقق من سلامة ملف MP4 ومدد الصوت والصورة وأبعاد الفيديو قبل اعتماده."""
    if not os.path.isfile(file_path) or os.path.getsize(file_path) < 1024:
        raise RuntimeError("ملف الفيديو الناتج مفقود أو أصغر من الحجم المتوقع.")

    cmd = [
        "ffprobe", "-v", "error", "-show_entries",
        "format=duration:stream=codec_type,duration,width,height",
        "-of", "json", file_path
    ]
    result = subprocess.run(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, check=True
    )
    metadata = json.loads(result.stdout)
    streams = metadata.get("streams", [])
    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
    if len(video_streams) != 1 or len(audio_streams) != 1:
        raise RuntimeError("الفيديو الناتج يجب أن يحتوي مسار صورة واحداً ومسار صوت واحداً بالضبط.")

    video = video_streams[0]
    audio = audio_streams[0]
    if (video.get("width"), video.get("height")) != (1080, 1920):
        raise RuntimeError(
            f"أبعاد الفيديو غير صحيحة: {video.get('width')}x{video.get('height')} بدلاً من 1080x1920."
        )

    format_duration = float(metadata.get("format", {}).get("duration", 0) or 0)
    video_duration = float(video.get("duration", format_duration) or format_duration)
    audio_duration = float(audio.get("duration", format_duration) or format_duration)
    tolerance = 0.12  # هامش تقني صغير لا يتجاوز عدة إطارات عند 30 FPS.

    if format_duration < expected_duration - tolerance:
        raise RuntimeError(
            f"مدة ملف MP4 أقصر من المطلوب: {format_duration:.3f}s من أصل {expected_duration:.3f}s."
        )
    if video_duration < expected_duration - tolerance:
        raise RuntimeError(
            f"مسار الصورة أقصر من المطلوب: {video_duration:.3f}s من أصل {expected_duration:.3f}s."
        )
    if audio_duration < expected_duration - tolerance:
        raise RuntimeError(
            f"مسار الصوت أقصر من المطلوب: {audio_duration:.3f}s من أصل {expected_duration:.3f}s."
        )
    return {
        "duration": format_duration,
        "video_duration": video_duration,
        "audio_duration": audio_duration,
        "width": video["width"],
        "height": video["height"],
    }


def prepare_clean_ayah_wav(mp3_path, wav_path):
    """يفك ترميز ملف الآية كاملاً إلى WAV دون حذف الصمت أو قص بدايتها ونهايتها."""
    run_ffmpeg([
        "ffmpeg", "-y", "-i", mp3_path,
        "-map", "0:a:0", "-vn",
        "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
        wav_path
    ])
    dur = get_media_duration(wav_path)
    if dur < 0.4:
        raise RuntimeError("ملف التلاوة أقصر من الحد المتوقع؛ رُفض لتجنب إنتاج مقطع ناقص.")
    return dur


def fetch_and_validate_mushaf_png(surah, ayah):
    """يجلب صورة المصحف ويتحقق أن الآية ليست عملاقة (أقل من 4.5 أسطر) للحفاظ على وضوح الخط."""
    raw_img_path = os.path.join(WORK_DIR, f"raw_{surah}_{ayah}.png")
    if not os.path.exists(raw_img_path):
        img_url = f"https://everyayah.com/data/images_png/{surah}_{ayah}.png"
        r = requests.get(img_url, timeout=20)
        if r.status_code != 200 or len(r.content) < 500:
            return None
        with open(raw_img_path, "wb") as f:
            f.write(r.content)

    with Image.open(raw_img_path) as img:
        if img.width <= 0 or (img.height / img.width) > MAX_MUSHAF_ASPECT:
            return None
    return raw_img_path


def get_arabic_font(size):
    os.makedirs(WORK_DIR, exist_ok=True)
    font_path = os.path.join(WORK_DIR, "arabic_font.ttf")
    if not os.path.exists(font_path):
        font_urls = [
            "https://raw.githubusercontent.com/google/fonts/main/ofl/tajawal/Tajawal-Medium.ttf",
            "https://raw.githubusercontent.com/google/fonts/main/ofl/amiri/Amiri-Regular.ttf",
        ]
        for url in font_urls:
            try:
                r = requests.get(url, timeout=15)
                if r.status_code == 200 and len(r.content) > 10000:
                    with open(font_path, "wb") as f:
                        f.write(r.content)
                    break
            except Exception:
                continue

    if os.path.exists(font_path):
        return ImageFont.truetype(font_path, size)

    for sys_font in (
        "/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if os.path.exists(sys_font):
            return ImageFont.truetype(sys_font, size)

    return ImageFont.load_default()


def fetch_tafsir(surah, ayah):
    """يجلب «المختصر في تفسير القرآن الكريم» من مصدرين مع إعادة المحاولة قبل أي بديل."""
    mokhtasar_sources = [
        (f"https://quranenc.com/api/v1/translation/aya/arabic_mokhtasar/{surah}/{ayah}", lambda d: d.get("result", {}).get("translation", "")),
        (f"https://api.quran.com/api/v4/tafsirs/171/by_ayah/{surah}:{ayah}", lambda d: d.get("tafsir", {}).get("text", "")),
    ]
    for url, extractor in mokhtasar_sources:
        for attempt in range(2):
            try:
                r = requests.get(url, timeout=12)
                if r.status_code == 200:
                    raw_text = extractor(r.json()) or ""
                    clean = re.sub(r"<[^>]+>", "", raw_text)
                    clean = re.sub(r"\[\s*\d+\s*\]", "", clean)
                    clean = re.sub(r"⦗\s*\d+\s*⦘", "", clean)
                    clean = re.sub(r"\s+", " ", clean).strip()
                    if clean:
                        return clean
            except Exception:
                if attempt == 0:
                    time.sleep(0.5)
                continue

    # لا نستبدل «المختصر» بتفسير آخر بصمت؛ عند تعذر المصدرين لا نعرض تفسيراً غير مطابق للاختيار.
    return ""


def split_tafsir_chunks(tafsir_text, max_lines=2, wrap_width=46):
    """يقسّم التفسير إلى شرائح خفيفة (بحد أقصى سطرين) لسهولة القراءة دون ازدحام."""
    clean = re.sub(r"\s+", " ", (tafsir_text or "")).strip()
    if not clean:
        return []

    raw_clauses = [c.strip() for c in re.split(r"(?<=[،؛.؟!:])\s+", clean) if c.strip()]
    units = []
    for clause in raw_clauses:
        if len(textwrap.wrap(clause, width=wrap_width)) <= max_lines:
            units.append(clause)
        else:
            words = clause.split(" ")
            cur = []
            for w in words:
                trial = " ".join(cur + [w])
                if cur and len(textwrap.wrap(trial, width=wrap_width)) > max_lines:
                    units.append(" ".join(cur))
                    cur = [w]
                else:
                    cur.append(w)
            if cur:
                units.append(" ".join(cur))

    chunks = []
    cur_chunk = ""
    for unit in units:
        trial = f"{cur_chunk} {unit}".strip() if cur_chunk else unit
        if cur_chunk and len(textwrap.wrap(trial, width=wrap_width)) > max_lines:
            chunks.append(cur_chunk)
            cur_chunk = unit
        else:
            cur_chunk = trial
    if cur_chunk:
        chunks.append(cur_chunk)

    return chunks


def prepare_mushaf_overlay(raw_png_path, overlay_name, tafsir_chunk="", doc_header=""):
    """يرسم لوحة الآية مع تظليل سينمائي ناعم خلف النصوص يضمن التباين مهما كانت إضاءة الخلفية."""
    src = Image.open(raw_png_path).convert("RGBA")
    _, _, _, a0 = src.getpixel((0, 0))

    if a0 == 0:
        _, _, _, alpha = src.split()
    else:
        gray = src.convert("L")
        alpha = gray.point(lambda p: 0 if p >= 248 else min(255, int((255 - p) * 1.15)))

    canvas_w, canvas_h = 1080, 1920
    safe_top = 300
    safe_bottom = 1330
    max_content_h = safe_bottom - safe_top

    tafsir_lines = textwrap.wrap(tafsir_chunk, width=46) if tafsir_chunk else []
    tafsir_font_size = 34
    line_height = 50
    tafsir_gap = 40 if tafsir_lines else 0
    tafsir_block_h = (len(tafsir_lines) * line_height + tafsir_gap) if tafsir_lines else 0

    target_w = 960
    ratio = target_w / src.width
    target_h = int(src.height * ratio)

    max_ayah_h = max(360, max_content_h - tafsir_block_h)
    if target_h > max_ayah_h:
        target_h = max_ayah_h
        target_w = int(src.width * (target_h / src.height))

    upscaled_alpha = alpha.resize((target_w, target_h), Image.Resampling.LANCZOS)
    preserved_alpha = upscaled_alpha.point(lambda a: 0 if a <= 6 else min(255, int(a * 1.32)))

    mushaf_white = Image.new("RGBA", (target_w, target_h), (255, 255, 255, 255))
    mushaf_white.putalpha(preserved_alpha)

    halo_alpha = preserved_alpha.filter(ImageFilter.GaussianBlur(radius=2.2)).point(
        lambda a: min(255, int(a * 2.4))
    )
    halo_layer = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 255))
    halo_layer.putalpha(halo_alpha)

    drop_shadow_alpha = preserved_alpha.filter(ImageFilter.GaussianBlur(radius=5.0)).point(
        lambda a: min(220, int(a * 1.4))
    )
    drop_shadow = Image.new("RGBA", (target_w, target_h), (0, 0, 0, 255))
    drop_shadow.putalpha(drop_shadow_alpha)

    total_block_h = target_h + tafsir_block_h
    start_y = safe_top + max(0, (max_content_h - total_block_h) // 2)

    canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

    # هالة تظليل سينمائية ناعمة في منطقة المحتوى لمنع وهج الشمس أو الأضواء خلف النص
    scrim_layer = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    scrim_draw = ImageDraw.Draw(scrim_layer)
    scrim_top = 185
    scrim_bottom = min(1450, start_y + total_block_h + 95)
    scrim_draw.rounded_rectangle(
        [(36, scrim_top), (canvas_w - 36, scrim_bottom)],
        radius=70,
        fill=(0, 0, 0, 78)
    )
    scrim_blurred = scrim_layer.filter(ImageFilter.GaussianBlur(radius=45))
    canvas = Image.alpha_composite(canvas, scrim_blurred)

    text_shadow_layer = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(text_shadow_layer)
    tmp_draw = ImageDraw.Draw(canvas)

    header_info = None
    if doc_header:
        h_font = get_arabic_font(28)
        h_kwargs = {"font": h_font, "direction": "rtl", "language": "ar"}
        h_bbox = tmp_draw.textbbox((0, 0), doc_header, **h_kwargs)
        hx = (canvas_w - (h_bbox[2] - h_bbox[0])) // 2
        hy = 220
        header_info = (hx, hy, h_font)
        shadow_draw.text(
            (hx, hy + 2), doc_header,
            fill=(0, 0, 0, 240),
            stroke_width=4,
            stroke_fill=(0, 0, 0, 240),
            **h_kwargs
        )

    tafsir_positions = []
    t_font = get_arabic_font(tafsir_font_size) if tafsir_lines else None
    if tafsir_lines:
        curr_y = start_y + target_h + tafsir_gap
        for line in tafsir_lines:
            kwargs = {"font": t_font, "direction": "rtl", "language": "ar"}
            bbox = tmp_draw.textbbox((0, 0), line, **kwargs)
            line_w = bbox[2] - bbox[0]
            lx = (canvas_w - line_w) // 2
            tafsir_positions.append((lx, curr_y, line))
            shadow_draw.text(
                (lx, curr_y + 3), line,
                fill=(0, 0, 0, 248),
                stroke_width=5,
                stroke_fill=(0, 0, 0, 248),
                **kwargs
            )
            curr_y += line_height

    blurred_text_shadow = text_shadow_layer.filter(ImageFilter.GaussianBlur(radius=4.5))
    canvas = Image.alpha_composite(canvas, blurred_text_shadow)
    draw = ImageDraw.Draw(canvas)

    if header_info:
        hx, hy, h_font = header_info
        h_kwargs = {"font": h_font, "direction": "rtl", "language": "ar"}
        draw.text(
            (hx, hy), doc_header,
            fill=(242, 218, 160, 252),
            stroke_width=2,
            stroke_fill=(0, 0, 0, 230),
            **h_kwargs
        )

    if WATERMARK_TEXT:
        wm_font = get_arabic_font(26)
        wm_text = " ".join(list(WATERMARK_TEXT)) if WATERMARK_TEXT.isascii() else WATERMARK_TEXT
        wm_bbox = draw.textbbox((0, 0), wm_text, font=wm_font)
        wm_x = (canvas_w - (wm_bbox[2] - wm_bbox[0])) // 2
        wm_y = 175
        draw.text((wm_x + 2, wm_y + 2), wm_text, font=wm_font, fill=(0, 0, 0, 180))
        draw.text((wm_x, wm_y), wm_text, font=wm_font, fill=(255, 255, 255, 175))

    x = (canvas_w - target_w) // 2
    canvas.paste(drop_shadow, (x + 2, start_y + 5), drop_shadow)
    canvas.paste(halo_layer, (x, start_y), halo_layer)
    canvas.paste(halo_layer, (x, start_y), halo_layer)
    canvas.paste(mushaf_white, (x, start_y), mushaf_white)

    for lx, ly, line in tafsir_positions:
        kwargs = {"font": t_font, "direction": "rtl", "language": "ar"}
        draw.text(
            (lx, ly), line,
            fill=(255, 255, 255, 255),
            stroke_width=2,
            stroke_fill=(0, 0, 0, 240),
            **kwargs
        )

    overlay_path = os.path.join(WORK_DIR, overlay_name)
    canvas.save(overlay_path)
    return overlay_path


def probe_next_range(surahs_map, profile_key, start_surah, start_ayah):
    """يجلب المدى التالي المتصل من الآيات لسورة واحدة دون تخطي أي ملف مفقود."""
    if profile_key not in RECITER_PROFILES:
        raise RuntimeError(f"مصدر التلاوة غير معروف: {profile_key}")
    if start_surah not in surahs_map:
        raise RuntimeError(f"رقم السورة غير موجود: {start_surah}")

    total_ayahs = int(surahs_map[start_surah]["numberOfAyahs"])
    if not (1 <= start_ayah <= total_ayahs):
        raise RuntimeError(f"موضع الآية غير صالح: {start_surah}:{start_ayah}")

    os.makedirs(WORK_DIR, exist_ok=True)
    prof = RECITER_PROFILES[profile_key]
    selected = []
    total_audio_dur = 0.0

    for ayah in range(start_ayah, total_ayahs + 1):
        key = f"{profile_key}:{start_surah}:{ayah}"
        known_issue = KNOWN_WRONG_AYAH_FILES.get((profile_key, start_surah, ayah))
        if known_issue:
            raise RuntimeError(
                f"KNOWN_SOURCE_AUDIO_ISSUE: {profile_key} {start_surah}:{ayah}: {known_issue} "
                "تم إيقاف هذا المسار دون تخطي الآية؛ يلزم تسجيل بديل موثوق."
            )

        basmala_split = 0.0
        basmala_img = None
        if ayah == 1:
            basmala_split = detect_basmala_split(start_surah, profile_key)
            if basmala_split is None:
                save_basmala_review(profile_key, start_surah)
                raise RuntimeError(
                    f"BASMALA_REVIEW_REQUIRED: لم يُوثّق موضع البسملة للمصدر {profile_key} في السورة {start_surah}. "
                    f"سُجّلت في {BASMALA_REVIEW_FILE}؛ لم يتم تخمين التوقيت أو تجاوز الآية."
                )
            if basmala_split > 0.0:
                basmala_img = fetch_and_validate_mushaf_png(1, 1)
                if not basmala_img:
                    raise RuntimeError("تعذر جلب لوحة البسملة؛ لم يتم اعتماد المقطع.")

        audio_url = f"{prof['url']}/{start_surah:03d}{ayah:03d}.mp3"
        stem = f"{profile_key}_{start_surah:03d}_{ayah:03d}"
        mp3_path = os.path.join(WORK_DIR, stem + ".mp3")
        wav_path = os.path.join(WORK_DIR, stem + ".wav")
        try:
            response = requests.get(audio_url, timeout=20)
            if response.status_code != 200 or len(response.content) < 512:
                raise RuntimeError(
                    f"ملف صوت الآية غير متاح أو غير مكتمل ({response.status_code}): {start_surah}:{ayah} / {profile_key}"
                )
            with open(mp3_path, "wb") as f:
                f.write(response.content)
            duration = prepare_clean_ayah_wav(mp3_path, wav_path)
            if basmala_split > 0.0 and (duration - basmala_split) < 0.8:
                raise RuntimeError(f"توقيت البسملة غير متوافق مع مدة التسجيل عند {start_surah}:{ayah}.")
            raw_img = fetch_and_validate_mushaf_png(start_surah, ayah)
            if not raw_img:
                raise RuntimeError(f"صورة المصحف غير متاحة أو غير صالحة للآية {start_surah}:{ayah}.")
        except Exception as exc:
            # لا نتجاوز آية مفقودة؛ يبقى مؤشر التقدم عندها للمحاولة التالية.
            raise RuntimeError(f"تعذر تجهيز الآية {start_surah}:{ayah} للمصدر {profile_key}: {exc}") from exc

        candidate_count = len(selected) + 1
        candidate_total = total_audio_dur + duration
        candidate_video = candidate_total + max(0, candidate_count - 1) * INTER_AYAH_GAP + prof["pad_sec"]

        # إذا كانت الآية التالية ستتجاوز سقف الستوري، احتفظ بالمدى السابق ولا تقسّم الآية.
        # أما الآية المفردة الأطول من السقف فتُنتج كاملة حفاظاً على عدم بترها.
        if selected and candidate_video > prof["max_sec"]:
            break

        selected.append({
            "key": key,
            "ayah": ayah,
            "audio": wav_path,
            "raw_img": raw_img,
            "duration": duration,
            "basmala_split": basmala_split,
            "basmala_img": basmala_img,
        })
        total_audio_dur += duration

        current_video_dur = total_audio_dur + max(0, len(selected) - 1) * INTER_AYAH_GAP + prof["pad_sec"]
        if current_video_dur >= prof["min_sec"] or ayah == total_ayahs:
            break
        if current_video_dur > prof["max_sec"]:
            break

    if not selected:
        raise RuntimeError(f"لم يتم تجهيز أي آية للمصدر {profile_key} عند {start_surah}:{start_ayah}.")
    return selected

def attach_visuals(surah, surah_name, reciter_name, timed_items):
    """يجهّز لوحات المصحف والتفسير (مع لوحة البسملة عند توثيقها) متزامنة بدقة مع الصوت."""
    start_a = timed_items[0]["ayah"]
    end_a = timed_items[-1]["ayah"]
    ayah_label = f"الآية {start_a}" if start_a == end_a else f"الآيات ({start_a} - {end_a})"
    clean_surah_name = strip_arabic_diacritics(surah_name)
    doc_header = f"{clean_surah_name} | {ayah_label}  •  {reciter_name}"

    visual_segments = []
    num_items = len(timed_items)

    for idx, item in enumerate(timed_items):
        ayah = item["ayah"]
        raw_img_path = item["raw_img"]
        basmala_split = item.get("basmala_split", 0.0)
        basmala_img = item.get("basmala_img")

        gap_tail = INTER_AYAH_GAP if idx < num_items - 1 else 0.0
        ayah_display_dur = max(0.5, item["duration"] - basmala_split) + gap_tail

        if basmala_split > 0.0 and basmala_img:
            ov_basmala = prepare_mushaf_overlay(
                basmala_img, f"overlay_basmala_s{surah}.png",
                tafsir_chunk="", doc_header=doc_header
            )
            visual_segments.append({"overlay": ov_basmala, "duration": basmala_split})

        tafsir_text = fetch_tafsir(surah, ayah)
        if not tafsir_text:
            raise RuntimeError(
                f"تعذر جلب المختصر في التفسير للآية {surah}:{ayah}؛ تم إيقاف المقطع بدلاً من استبدال التفسير أو إخفائه."
            )
        chunks = split_tafsir_chunks(tafsir_text, max_lines=2, wrap_width=46)

        if not chunks:
            ov = prepare_mushaf_overlay(
                raw_img_path, f"overlay_a{ayah}_c0.png",
                tafsir_chunk="", doc_header=doc_header
            )
            visual_segments.append({"overlay": ov, "duration": ayah_display_dur})
        else:
            weights = [max(8, len(c)) for c in chunks]
            total_w = sum(weights)
            chunk_durs = [ayah_display_dur * (w / total_w) for w in weights]
            for c_idx, (chunk_text, c_dur) in enumerate(zip(chunks, chunk_durs)):
                ov = prepare_mushaf_overlay(
                    raw_img_path, f"overlay_a{ayah}_c{c_idx}.png",
                    tafsir_chunk=chunk_text, doc_header=doc_header
                )
                visual_segments.append({"overlay": ov, "duration": c_dur})

    return visual_segments


def get_valid_video_url(videos_dict):
    for quality in ("medium", "large", "small"):
        vid = videos_dict.get(quality)
        if vid and vid.get("url"):
            return vid["url"], vid.get("width", 0), vid.get("height", 0)
    return None, 0, 0


def is_clean_nature_hit(hit, min_duration=10):
    """يتأكد أن المقطع طبيعة صافية خالية من الأشخاص والأنشطة وبمدة مناسبة."""
    if hit.get("duration", 0) < min_duration:
        return False
    tags_raw = (hit.get("tags") or "").lower()
    words = set(re.findall(r"[a-z]+", tags_raw))
    if not words.isdisjoint(EXCLUDED_BG_TAGS):
        return False
    return len(words & REQUIRED_NATURE_TAGS) >= 2


def fetch_nature_backgrounds(history, target_duration, allow_reset=True):
    """يسحب 2 إلى 3 مشاهد طبيعة مختلفة لتتلاشى في بعضها بهدوء دون كشف مفتاح API في السجلات."""
    if not PIXABAY_API_KEY:
        raise RuntimeError("متغير PIXABAY_API_KEY غير مضبوط في إعدادات السيرفر.")

    queries = list(BG_QUERIES)
    random.shuffle(queries)
    used_vids = set(history["used_video_ids"])
    local_uploaders = set(BATCH_UPLOADERS)

    selected_clips = []
    covered_dur = 0.0
    needed_dur = target_duration + 1.5
    max_clips = max(4, min(24, int(needed_dur / 8) + 3))

    for min_dur in (12, 8):
        for query in queries:
            if covered_dur >= needed_dur or len(selected_clips) >= max_clips:
                break

            url = "https://pixabay.com/api/videos/"
            params = {
                "key": PIXABAY_API_KEY,
                "q": query,
                "category": "nature",
                "video_type": "film",
                "safesearch": "true",
                "page": random.randint(1, 10),
                "per_page": 35
            }
            try:
                resp = requests.get(url, params=params, timeout=15)
                if resp.status_code == 400 and params["page"] > 1:
                    params["page"] = 1
                    resp = requests.get(url, params=params, timeout=15)
            except requests.RequestException as e:
                raise RuntimeError(f"تعذر الاتصال بخدمة Pixabay ({type(e).__name__})") from None

            if not resp.ok:
                raise RuntimeError(f"Pixabay error {resp.status_code}")
            hits = resp.json().get("hits", [])

            random.shuffle(hits)
            ordered_hits = sorted(
                hits,
                key=lambda h: 0 if get_valid_video_url(h.get("videos", {}))[2] > get_valid_video_url(h.get("videos", {}))[1] else 1
            )

            for hit in ordered_hits:
                if covered_dur >= needed_dur or len(selected_clips) >= max_clips:
                    break
                vid_id = hit["id"]
                if vid_id in used_vids or any(c["id"] == vid_id for c in selected_clips):
                    continue
                if hit.get("user_id") in local_uploaders:
                    continue
                if not is_clean_nature_hit(hit, min_duration=min_dur):
                    continue

                v_url, _, _ = get_valid_video_url(hit.get("videos", {}))
                if not v_url:
                    continue

                bg_path = os.path.join(WORK_DIR, f"bg_{len(selected_clips)}.mp4")
                try:
                    with requests.get(v_url, stream=True, timeout=45) as r:
                        if not r.ok:
                            continue
                        with open(bg_path, "wb") as f:
                            for chunk in r.iter_content(chunk_size=8192):
                                f.write(chunk)
                    raw_dur = get_media_duration(bg_path)
                except Exception:
                    continue

                slow_dur = raw_dur * BG_SLOW_FACTOR
                if slow_dur <= BG_XFADE_SEC + 2.5:
                    continue

                if hit.get("user_id"):
                    local_uploaders.add(hit["user_id"])

                selected_clips.append({
                    "id": vid_id,
                    "path": bg_path,
                    "slow_dur": slow_dur
                })
                if len(selected_clips) == 1:
                    covered_dur = slow_dur
                else:
                    covered_dur += (slow_dur - BG_XFADE_SEC)

        if covered_dur >= needed_dur:
            break

    if (not selected_clips or covered_dur + 0.05 < needed_dur) and allow_reset and history["used_video_ids"]:
        # انتهت مجموعة الخلفيات الفريدة؛ نعيد دورة الخلفيات فقط ولا نمس تقدم القرآن.
        history["used_video_ids"] = []
        save_history(history)
        return fetch_nature_backgrounds(history, target_duration, allow_reset=False)

    if not selected_clips:
        raise RuntimeError("لم يتم العثور على خلفيات طبيعية مناسبة في Pixabay.")

    # لا نعيد خلفية غير كافية ثم نعتمد على تجميد آخر إطار لإكمال الفيديو.
    if covered_dur + 0.05 < needed_dur:
        raise RuntimeError(
            f"مدة الخلفيات غير كافية: المتاح {covered_dur:.2f}s والمطلوب {needed_dur:.2f}s؛ أُلغي الإنتاج حفاظاً على اكتمال الفيديو."
        )

    BATCH_UPLOADERS.update(local_uploaders)
    return selected_clips


def render_video(surah_num, surah_name, timed_items, visual_segments, profile_key, cycle, history, label=""):
    prof = RECITER_PROFILES[profile_key]
    if not timed_items or not visual_segments:
        raise RuntimeError("بيانات التوقيت أو المقاطع المرئية فارغة؛ تم إيقاف الإنتاج.")

    start_ayah = timed_items[0]["ayah"]
    end_ayah = timed_items[-1]["ayah"]
    display_label = label or ("تلاوة مجودة خاشعة" if "mujawwad" in profile_key else "تلاوة مرتلة خاشعة")

    timings = []
    t_cursor = 0.0
    for seg in visual_segments:
        timings.append((t_cursor, t_cursor + seg["duration"]))
        t_cursor += seg["duration"]

    pad_s = prof["pad_sec"]
    audio_timeline_dur = sum(float(item["duration"]) for item in timed_items) + max(0, len(timed_items) - 1) * INTER_AYAH_GAP
    visual_timeline_dur = sum(float(seg["duration"]) for seg in visual_segments)
    if t_cursor <= 0 or pad_s <= 0:
        raise RuntimeError("بيانات التوقيت أو المقاطع المرئية غير صالحة؛ تم إيقاف الإنتاج.")
    if abs(audio_timeline_dur - visual_timeline_dur) > 0.08:
        raise RuntimeError(
            f"عدم تطابق توقيت الصوت والصورة: صوت={audio_timeline_dur:.3f}s، صورة={visual_timeline_dur:.3f}s."
        )

    total_video_dur = t_cursor + pad_s
    # لا تُقص آية مفردة طويلة؛ يسمح لها بتجاوز سقف الستوري إذا كانت كاملة وحدها.
    if total_video_dur > prof["max_sec"] + 0.001 and len(timed_items) > 1:
        raise RuntimeError(
            f"مدة المقطع {total_video_dur:.2f}s تتجاوز السقف؛ لن يتم قص الآيات أو فصل آية واحدة."
        )
    fade_start = max(0.0, total_video_dur - 1.0)
    afade_start = max(0.0, total_video_dur - 0.85)

    bg_clips = fetch_nature_backgrounds(history, total_video_dur)
    num_bg = len(bg_clips)
    num_segs = len(visual_segments)
    num_ayahs = len(timed_items)

    output_filename = (
        f"{profile_key}_cycle_{cycle:04d}_s{surah_num:03d}_"
        f"a{start_ayah:03d}_{end_ayah:03d}.mp4"
    )
    archive_dir = os.path.join(OUTPUT_DIR, profile_key, f"cycle_{cycle:04d}")
    os.makedirs(archive_dir, exist_ok=True)
    output_path = os.path.join(archive_dir, output_filename)
    os.makedirs(WORK_DIR, exist_ok=True)
    render_path = os.path.join(WORK_DIR, f"rendering_{output_filename}")
    compressed_path = os.path.join(WORK_DIR, f"compressed_{output_filename}")

    cmd = ["ffmpeg", "-y"]
    for clip in bg_clips:
        cmd.extend(["-i", clip["path"]])
    for seg in visual_segments:
        cmd.extend(["-i", seg["overlay"]])
    for item in timed_items:
        cmd.extend(["-i", item["audio"]])

    filter_parts = []
    for i in range(num_bg):
        # حركة انزياح سينمائية هادئة جداً محددة بالبكسل (43 أفقياً، 77 رأسياً)
        filter_parts.append(
            f"[{i}:v]setpts={BG_SLOW_FACTOR:.2f}*PTS,fps=30,"
            f"scale=1166:2074:force_original_aspect_ratio=increase,"
            f"crop=1080:1920:'(iw-1080)/2+43*sin(t*0.18)':'(ih-1920)/2+77*cos(t*0.14)',"
            f"setsar=1,format=yuv420p[bg_raw_{i}]"
        )

    cur_bg = "bg_raw_0"
    cur_dur = bg_clips[0]["slow_dur"]
    for i in range(1, num_bg):
        offset = max(0.5, cur_dur - BG_XFADE_SEC)
        next_bg = f"bg_xf_{i}"
        filter_parts.append(
            f"[{cur_bg}][bg_raw_{i}]xfade=transition=fade:duration={BG_XFADE_SEC:.2f}:offset={offset:.2f}[{next_bg}]"
        )
        cur_bg = next_bg
        cur_dur = offset + bg_clips[i]["slow_dur"]

    filter_parts.append(
        f"[{cur_bg}]tpad=stop_mode=clone:stop_duration=6,eq=brightness=-0.29:contrast=1.05:saturation=1.08[bg]"
    )

    last_v = "bg"
    for idx, (start_t, end_t) in enumerate(timings):
        next_v = f"v{idx}"
        img_input = num_bg + idx
        effective_end = total_video_dur if idx == len(timings) - 1 else end_t
        filter_parts.append(
            f"[{last_v}][{img_input}:v]overlay=0:0:enable='between(t,{start_t:.3f},{effective_end:.3f})'[{next_v}]"
        )
        last_v = next_v

    filter_parts.append(f"[{last_v}]fade=t=out:st={fade_start:.3f}:d=1.0[vout]")

    audio_start_idx = num_bg + num_segs
    if num_ayahs == 1:
        filter_parts.append(f"[{audio_start_idx}:a]anull[raw_a]")
    else:
        # نصل ملفات الآيات مباشرة دون إدخال anullsrc؛ نحافظ على الوقف الطبيعي
        # المسجل داخل ملفات القارئ ولا نصنع توقفاً ثابتاً بين كل آية وأخرى.
        concat_tokens = [f"[{audio_start_idx + i}:a]" for i in range(num_ayahs)]
        filter_parts.append(
            f"{''.join(concat_tokens)}concat=n={num_ayahs}:v=0:a=1[raw_a]"
        )

    filter_parts.append(
        f"[raw_a]{prof['echo']},loudnorm=I=-14:TP=-1.5:LRA=11,"
        f"apad=pad_dur={pad_s:.2f},afade=t=out:st={afade_start:.3f}:d=0.85[aout]"
    )

    cmd.extend([
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vout]",
        "-map", "[aout]",
        "-t", f"{total_video_dur:.3f}",
        "-r", "30",
        "-c:v", "libx264", "-crf", "19", "-maxrate", "5500k", "-bufsize", "11000k",
        "-preset", "veryfast", "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        "-c:a", "aac", "-ar", "44100", "-b:a", "192k",
        render_path
    ])

    run_ffmpeg(cmd)
    validate_rendered_video(render_path, total_video_dur)

    max_bytes = 48 * 1024 * 1024
    if os.path.getsize(render_path) > max_bytes:
        target_v_kbps = max(1200, int((44 * 1024 * 8) / total_video_dur) - 192)
        run_ffmpeg([
            "ffmpeg", "-y", "-i", render_path,
            "-c:v", "libx264", "-b:v", f"{target_v_kbps}k",
            "-maxrate", f"{target_v_kbps}k", "-bufsize", f"{target_v_kbps * 2}k",
            "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-c:a", "copy", compressed_path
        ])
        validate_rendered_video(compressed_path, total_video_dur)
        os.replace(compressed_path, render_path)

    # لا نستبدل أي فيديو سليم سابق إلا بعد نجاح التحقق من الناتج الجديد.
    validate_rendered_video(render_path, total_video_dur)
    shutil.move(render_path, output_path)

    # تحديث التقدم وسجل الخلفيات يتم في build_next_clip_for_profile بعد اعتماد ملف الفيديو.

    clean_surah_name = strip_arabic_diacritics(surah_name)
    tags_str = " ".join(prof["hashtags"][:5])
    caption = (
        f"تلاوة خاشعة بصوت {prof['reciter_name']} 🤍\n"
        f"📖 {clean_surah_name} | الآيات ({start_ayah} - {end_ayah})\n"
        f"المصدر الصوتي: EveryAyah.com\n\n"
        f"{tags_str}"
    )

    return {
        "id": f"{profile_key}_cycle_{cycle:04d}_s{surah_num:03d}_a{start_ayah:03d}_{end_ayah:03d}",
        "file_path": output_path,
        "reciter_id": prof["reciter_id"],
        "reciter_name": prof["reciter_name"],
        "reciter_short": prof["short_name"],
        "surah_name": clean_surah_name,
        "ayah_range": f"{start_ayah}-{end_ayah}",
        "style": display_label,
        "duration": round(total_video_dur, 1),
        "caption": caption,
        "status": "pending",
        "profile_key": profile_key,
        "cycle": cycle,
        "used_background_ids": [clip["id"] for clip in bg_clips],
    }


def get_profile_progress(history, profile_key):
    return history["profile_progress"][profile_key]


def advance_profile_progress(history, profile_key, last_surah, last_ayah, surahs_map):
    """يحرك مؤشر هذا المصدر فقط؛ عند آخر آية يبدأ دورة جديدة من الفاتحة."""
    progress = get_profile_progress(history, profile_key)
    total_ayahs = int(surahs_map[last_surah]["numberOfAyahs"])
    if last_ayah < total_ayahs:
        progress["surah"] = last_surah
        progress["ayah"] = last_ayah + 1
    elif last_surah < 114:
        progress["surah"] = last_surah + 1
        progress["ayah"] = 1
    else:
        progress["surah"] = 1
        progress["ayah"] = 1
        progress["cycle"] += 1
        progress["completed_cycles"] += 1


def build_next_clip_for_profile(surahs_map, history, profile_key):
    """ينتج المدى التالي المتصل لهذا القارئ/النمط ويحفظ تقدمه بعد نجاح الفيديو."""
    if profile_key not in RECITER_PROFILES:
        raise RuntimeError(f"مصدر التلاوة غير معروف: {profile_key}")

    progress = get_profile_progress(history, profile_key)
    surah_num = progress["surah"]
    start_ayah = progress["ayah"]
    cycle = progress["cycle"]
    if surah_num not in surahs_map or not (1 <= start_ayah <= int(surahs_map[surah_num]["numberOfAyahs"])):
        raise RuntimeError(
            f"مؤشر التقدم غير صالح للمصدر {profile_key}: {surah_num}:{start_ayah}؛ لم يتم تصحيحه تلقائياً."
        )

    if os.path.exists(WORK_DIR):
        shutil.rmtree(WORK_DIR)
    os.makedirs(WORK_DIR, exist_ok=True)

    timed = probe_next_range(surahs_map, profile_key, surah_num, start_ayah)
    surah_name = surahs_map[surah_num]["name"]
    reciter_name = RECITER_PROFILES[profile_key]["reciter_name"]
    visuals = attach_visuals(surah_num, surah_name, reciter_name, timed)
    label = "تلاوة مجودة خاشعة" if "mujawwad" in profile_key else "تلاوة مرتلة خاشعة"

    clip_info = render_video(
        surah_num, surah_name, timed, visuals, profile_key, cycle, history, label=label
    )

    # لا يتقدم المؤشر إلا بعد إنتاج الملف والتحقق منه ونقله إلى الأرشيف.
    last_ayah = timed[-1]["ayah"]
    advance_profile_progress(history, profile_key, surah_num, last_ayah, surahs_map)
    history["used_video_ids"].extend(clip_info.pop("used_background_ids", []))
    save_history(history)
    clip_info["next_position"] = {
        "surah": history["profile_progress"][profile_key]["surah"],
        "ayah": history["profile_progress"][profile_key]["ayah"],
        "cycle": history["profile_progress"][profile_key]["cycle"],
    }
    return clip_info



def save_batch_atomic(batch_items):
    """يحفظ pending_batch.json ذرياً حتى لا يتلف الملف عند انقطاع الكتابة."""
    batch_dir = os.path.dirname(os.path.abspath(BATCH_FILE))
    os.makedirs(batch_dir, exist_ok=True)
    temp_path = f"{BATCH_FILE}.{os.getpid()}.tmp"

    try:
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(batch_items, f, ensure_ascii=False, indent=2)
            f.flush()
            os.fsync(f.fileno())
        # يجب أن يكون الملف المؤقت في المجلد نفسه لضمان أن الاستبدال ذري.
        os.replace(temp_path, BATCH_FILE)
    finally:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass


def load_existing_batch():
    """يقرأ قائمة الدفعة السابقة مع الحفاظ على العناصر السليمة دون دمج أنماط القارئ."""
    if not os.path.exists(BATCH_FILE):
        return []
    try:
        with open(BATCH_FILE, "r", encoding="utf-8") as f:
            old_items = json.load(f)
        if not isinstance(old_items, list):
            return []
        return [
            item for item in old_items
            if isinstance(item, dict)
            and item.get("file_path")
            and os.path.exists(item["file_path"])
        ]
    except Exception:
        return []

def validate_surah_catalog(surahs_map):
    """يتحقق من اكتمال فهرس السور الـ114 وعدد آيات كل سورة قبل الإنتاج."""
    if len(surahs_map) != 114 or set(surahs_map) != set(range(1, 115)):
        raise RuntimeError("فهرس القرآن غير مكتمل: يجب توفر السور الـ114 جميعاً.")
    total = 0
    for surah_num in range(1, 115):
        info = surahs_map[surah_num]
        count = info.get("numberOfAyahs")
        if not isinstance(count, int) or count < 1:
            raise RuntimeError(f"عدد آيات السورة {surah_num} غير صالح.")
        total += count
    if total != 6236:
        raise RuntimeError(f"إجمالي الآيات في الفهرس غير متوقع: {total} بدلاً من 6236.")
    print("✅ فهرس السور الـ114 مكتمل ويحتوي 6236 آية.")


def save_daily_manifest(batch_items):
    """يحفظ عناصر دفعة اليوم ذرياً مع إبقاء ملفات الأرشيف الدائمة دون حذف."""
    unique = {}
    for item in batch_items:
        if isinstance(item, dict) and item.get("id"):
            unique[item["id"]] = item
    ordered = list(unique.values())[-DAILY_LIMIT:]
    save_batch_atomic(ordered)
    return ordered

def choose_daily_profiles(history):
    """يختار DAILY_LIMIT مصدراً بالتناوب ويضمن وصول الدور إلى كل ملفات التلاوة."""
    count = len(PROFILE_SCHEDULE)
    if count == 0:
        raise RuntimeError("لم يتم تعريف أي مصدر تلاوة.")
    start = history["scheduler_index"] % count
    chosen = [PROFILE_SCHEDULE[(start + offset) % count] for offset in range(min(DAILY_LIMIT, count))]
    history["scheduler_index"] = (start + len(chosen)) % count
    return chosen


def run_daily_batch():
    if not features.check("raqm"):
        raise RuntimeError("دعم تشكيل العربية (libraqm) غير متوفر في Pillow؛ تم الإيقاف لمنع تقطع نص التفسير.")

    surah_response = requests.get("https://api.alquran.cloud/v1/surah", timeout=15)
    surah_response.raise_for_status()
    surah_payload = surah_response.json()
    if surah_payload.get("code") != 200 or not isinstance(surah_payload.get("data"), list):
        raise RuntimeError("تعذر الحصول على بيانات السور بصورة صحيحة؛ تم إيقاف الإنتاج.")
    surahs_map = {item["number"]: item for item in surah_payload["data"]}
    validate_surah_catalog(surahs_map)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    history = load_history()
    if not (GITHUB_TOKEN and GITHUB_REPO):
        print(
            "⚠️ مزامنة التقدم مع GitHub غير مفعّلة؛ سيُحفظ history.json محلياً فقط. "
            "استخدم قرصاً دائماً أو اضبط GITHUB_TOKEN وGITHUB_REPO عند التشغيل على بيئة مؤقتة."
        )
    print(
        f"📦 الأرشيف المحلي: {os.path.abspath(OUTPUT_DIR)} — "
        "يحتاج تخزيناً دائماً إذا كانت بيئة التشغيل تُحذف بعد كل مهمة."
    )
    BATCH_UPLOADERS.clear()

    # Round-robin بين كل أنماط التلاوة؛ لا يُهمَل المصدر السابع أو الثامن.
    todays_profiles = choose_daily_profiles(history)
    save_history(history)

    batch_items = load_existing_batch()
    succeeded_count = 0

    for idx, profile_key in enumerate(todays_profiles, start=1):
        progress = get_profile_progress(history, profile_key)
        print(
            f"⏳ [{idx}/{len(todays_profiles)}] {profile_key}: "
            f"الدورة {progress['cycle']} — السورة {progress['surah']}، الآية {progress['ayah']}"
        )
        try:
            clip_info = build_next_clip_for_profile(surahs_map, history, profile_key)
            batch_items.append(clip_info)
            batch_items = save_daily_manifest(batch_items)
            succeeded_count += 1
            next_pos = clip_info["next_position"]
            print(
                f"✅ {profile_key} -> {clip_info['file_path']} ({clip_info['duration']}s) | "
                f"التالي: {next_pos['surah']}:{next_pos['ayah']} / الدورة {next_pos['cycle']}"
            )
        except Exception as exc:
            print(
                f"❌ توقّف المصدر {profile_key} عند {progress['surah']}:{progress['ayah']} "
                f"دون تجاوز الآية أو تحريك المؤشر: {exc}"
            )
            continue

    if succeeded_count == 0:
        raise RuntimeError(
            "لم يُنتج أي فيديو في هذه الدفعة. راجع رسائل المصادر؛ لم يتم تخطي الآيات أو حذف الأرشيف."
        )

    save_daily_manifest(batch_items)
    if os.path.exists(WORK_DIR):
        shutil.rmtree(WORK_DIR)
    print(
        f"🎉 انتهت دفعة اليوم: {succeeded_count}/{len(todays_profiles)} فيديوهات جديدة. "
        f"الأرشيف الدائم موجود داخل {OUTPUT_DIR}/ ولن تُحذف فيديوهات الدورات السابقة."
    )

if __name__ == "__main__":
    run_daily_batch()
