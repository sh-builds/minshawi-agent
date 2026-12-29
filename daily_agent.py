import os
import re
import sys
import json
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
PAD_SEC = 1.2
BG_SLOW_FACTOR = 1.18     # تبطيء هادئ لحركة الطبيعة (حوالي 85% من السرعة الأصلية)
BG_XFADE_SEC = 2.0        # مدة التلاشي الناعم بين كل مشهد طبيعي والذي يليه
AUDIO_XFADE_SEC = 0.22    # مدة التداخل الصوتي والبصري الناعم بين الآيات لإزالة وقفة الصمت
MAX_MUSHAF_ASPECT = 0.72  # الحد الأقصى لنسبة ارتفاع صورة الآية إلى عرضها (لمنع الآيات العملاقة)

WATERMARK_TEXT = ""
WORK_DIR = "temp_build"
OUTPUT_DIR = "daily_videos"
HISTORY_FILE = "history.json"
BATCH_FILE = "pending_batch.json"

# البصمة الصوتية والإخراجية المخصصة لكل قارئ
RECITER_PROFILES = {
    "minshawi_mujawwad": {
        "reciter_id": "minshawi",
        "reciter_name": "الشيخ محمد صديق المنشاوي",
        "short_name": "المنشاوي",
        "url": "https://everyayah.com/data/Minshawy_Mujawwad_192kbps",
        "min_sec": 20.0,
        "max_sec": 75.0,
        "ideal_max_sec": 46.0,
        "pad_sec": 1.3,
        "echo": "aecho=0.85:0.90:55:0.22",
        "hashtags": ["#قرآن", "#المنشاوي", "#المنشاوي_مجود", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "minshawi_murattal": {
        "reciter_id": "minshawi",
        "reciter_name": "الشيخ محمد صديق المنشاوي",
        "short_name": "المنشاوي",
        "url": "https://everyayah.com/data/Minshawy_Murattal_128kbps",
        "min_sec": 20.0,
        "max_sec": 65.0,
        "ideal_max_sec": 45.0,
        "pad_sec": 1.2,
        "echo": "aecho=0.85:0.90:50:0.20",
        "hashtags": ["#قرآن", "#المنشاوي", "#تلاوات_خاشعة", "#راحة_نفسية", "#القرآن_الكريم"]
    },
    "abdulbasit_mujawwad": {
        "reciter_id": "abdulbasit",
        "reciter_name": "الشيخ عبد الباسط عبد الصمد",
        "short_name": "عبد الباسط",
        "url": "https://everyayah.com/data/Abdul_Basit_Mujawwad_128kbps",
        "min_sec": 22.0,
        "max_sec": 85.0,
        "ideal_max_sec": 55.0,
        "pad_sec": 1.4,
        "echo": "aecho=0.88:0.92:45:0.14",
        "hashtags": ["#قرآن", "#عبدالباسط_عبدالصمد", "#تلاوات_خاشعة", "#حنجرة_ذهبية", "#القرآن_الكريم"]
    },
    "abdulbasit_murattal": {
        "reciter_id": "abdulbasit",
        "reciter_name": "الشيخ عبد الباسط عبد الصمد",
        "short_name": "عبد الباسط",
        "url": "https://everyayah.com/data/Abdul_Basit_Murattal_192kbps",
        "min_sec": 20.0,
        "max_sec": 65.0,
        "ideal_max_sec": 45.0,
        "pad_sec": 1.2,
        "echo": "aecho=0.88:0.92:45:0.15",
        "hashtags": ["#قرآن", "#عبدالباسط_عبدالصمد", "#تلاوات_خاشعة", "#القرآن_الكريم", "#سكينة"]
    },
    "husary_mujawwad": {
        "reciter_id": "husary",
        "reciter_name": "الشيخ محمود خليل الحصري",
        "short_name": "الحصري",
        "url": "https://everyayah.com/data/Husary_128kbps_Mujawwad",
        "min_sec": 22.0,
        "max_sec": 70.0,
        "ideal_max_sec": 50.0,
        "pad_sec": 1.2,
        "echo": "aecho=0.88:0.92:42:0.13",
        "hashtags": ["#قرآن", "#الحصري", "#محمود_خليل_الحصري", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "husary_murattal": {
        "reciter_id": "husary",
        "reciter_name": "الشيخ محمود خليل الحصري",
        "short_name": "الحصري",
        "url": "https://everyayah.com/data/Husary_128kbps",
        "min_sec": 20.0,
        "max_sec": 60.0,
        "ideal_max_sec": 45.0,
        "pad_sec": 1.2,
        "echo": "aecho=0.88:0.92:40:0.13",
        "hashtags": ["#قرآن", "#الحصري", "#محمود_خليل_الحصري", "#تلاوة_هادئة", "#القرآن_الكريم"]
    },
    "dosari": {
        "reciter_id": "dosari",
        "reciter_name": "الشيخ ياسر الدوسري",
        "short_name": "الدوسري",
        "url": "https://everyayah.com/data/Yasser_Ad-Dussary_128kbps",
        "min_sec": 22.0,
        "max_sec": 68.0,
        "ideal_max_sec": 48.0,
        "pad_sec": 1.4,
        "echo": "aecho=0.84:0.88:62:0.24",
        "hashtags": ["#قرآن", "#ياسر_الدوسري", "#الشيخ_ياسر_الدوسري", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "qatami": {
        "reciter_id": "qatami",
        "reciter_name": "الشيخ ناصر القطامي",
        "short_name": "القطامي",
        "url": "https://everyayah.com/data/Nasser_Alqatami_128kbps",
        "min_sec": 22.0,
        "max_sec": 68.0,
        "ideal_max_sec": 48.0,
        "pad_sec": 1.5,
        "echo": "aecho=0.85:0.90:58:0.22",
        "hashtags": ["#قرآن", "#ناصر_القطامي", "#الشيخ_ناصر_القطامي", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    }
}

# مرتبة حسب أوقات الذروة اليومية (الصباح، الظهر، المساء، ذروة الليل، آخر الليل)
DAILY_SLOTS = ["husary", "abdulbasit", "qatami", "minshawi", "dosari"]

# جميع المقاطع المختارة تبدأ من الآية 2 فصاعداً لتجنب تضارب صوت البسملة مع رسم الآية الأولى
CURATED_GEMS = [
    # --- 1. الشيخ محمد صديق المنشاوي ---
    (31, 12, 13, "minshawi_mujawwad", "مقام النهاوند - وصايا لقمان"),
    (31, 16, 17, "minshawi_mujawwad", "مقام النهاوند - يا بني إنها إن تك مثقال حبة"),
    (12, 83, 86, "minshawi_murattal", "مقام النهاوند - إنما أشكو بثي وحزني إلى الله"),
    (59, 22, 24, "minshawi_mujawwad", "مقام النهاوند - هو الله الذي لا إله إلا هو"),
    (40, 44, 44, "minshawi_mujawwad", "مقام النهاوند - وأفوض أمري إلى الله"),
    (89, 27, 30, "minshawi_mujawwad", "مقام النهاوند - يا أيتها النفس المطمئنة"),
    (21, 83, 84, "minshawi_mujawwad", "مقام الحجاز - دعاء أيوب عليه السلام"),
    (21, 87, 88, "minshawi_mujawwad", "مقام الصبا - دعاء يونس عليه السلام"),
    (39, 53, 53, "minshawi_mujawwad", "مقام الحجاز - قل يا عبادي الذين أسرفوا"),
    (25, 63, 67, "minshawi_murattal", "تلاوة مرتلة خاشعة - وعباد الرحمن"),
    (50, 16, 19, "minshawi_murattal", "تلاوة مرتلة خاشعة - ونحن أقرب إليه من حبل الوريد"),
    (16, 96, 97, "minshawi_mujawwad", "مقام النهاوند - من عمل صالحا من ذكر أو أنثى"),

    # --- 2. الشيخ عبد الباسط عبد الصمد ---
    (93, 2, 11,  "abdulbasit_mujawwad", "تلاوة مجودة خاشعة - من سورة الضحى"),
    (94, 2, 8,   "abdulbasit_mujawwad", "تلاوة مجودة خاشعة - من سورة الشرح"),
    (95, 2, 8,   "abdulbasit_mujawwad", "تلاوة مجودة خاشعة - من سورة التين"),
    (81, 15, 29, "abdulbasit_mujawwad", "تلاوة مجودة - فلا أقسم بالخنس"),
    (82, 2, 8,   "abdulbasit_mujawwad", "تلاوة مجودة - من سورة الانفطار"),
    (49, 13, 13, "abdulbasit_mujawwad", "تلاوة مجودة - يا أيها الناس إنا خلقناكم"),
    (24, 35, 35, "abdulbasit_mujawwad", "تلاوة مجودة - الله نور السماوات والأرض"),
    (55, 2, 13,  "abdulbasit_murattal", "تلاوة مرتلة - علم القرآن"),
    (89, 27, 30, "abdulbasit_mujawwad", "تلاوة مجودة - يا أيتها النفس المطمئنة"),
    (97, 2, 5,   "abdulbasit_mujawwad", "تلاوة مجودة - من سورة القدر"),

    # --- 3. الشيخ محمود خليل الحصري ---
    (2, 285, 286, "husary_murattal", "تلاوة محققة خاشعة - آمن الرسول"),
    (3, 190, 194, "husary_murattal", "تلاوة محققة خاشعة - إن في خلق السماوات والأرض"),
    (17, 23, 25,  "husary_mujawwad", "تلاوة مجودة - وقضى ربك ألا تعبدوا إلا إياه"),
    (23, 2, 11,   "husary_murattal", "تلاوة محققة - الذين هم في صلاتهم خاشعون"),
    (33, 41, 44,  "husary_mujawwad", "تلاوة مجودة - يا أيها الذين آمنوا اذكروا الله"),
    (59, 21, 24,  "husary_murattal", "تلاوة محققة - لو أنزلنا هذا القرآن على جبل"),
    (67, 2, 5,    "husary_murattal", "تلاوة محققة - الذي خلق الموت والحياة"),
    (87, 2, 19,   "husary_murattal", "تلاوة محققة - من سورة الأعلى"),
    (103, 2, 3,   "husary_mujawwad", "تلاوة مجودة - من سورة العصر"),
    (2, 255, 255, "husary_mujawwad", "تلاوة مجودة - آية الكرسي"),

    # --- 4. الشيخ ياسر الدوسري ---
    (3, 26, 27,   "dosari", "تلاوة محرابية خاشعة - قل اللهم مالك الملك"),
    (14, 37, 41,  "dosari", "تلاوة خاشعة - دعاء إبراهيم عليه السلام"),
    (19, 2, 6,    "dosari", "تلاوة خاشعة - ذكر رحمة ربك عبده زكريا"),
    (20, 2, 8,    "dosari", "تلاوة خاشعة - ما أنزلنا عليك القرآن لتشقى"),
    (23, 115, 118,"dosari", "تلاوة خاشعة - أفحسبتم أنما خلقناكم عبثا"),
    (39, 73, 75,  "dosari", "تلاوة خاشعة - وسيق الذين اتقوا ربهم إلى الجنة"),
    (50, 19, 22,  "dosari", "تلاوة خاشعة - وجاءت سكرة الموت بالحق"),
    (67, 2, 5,    "dosari", "تلاوة خاشعة - الذي خلق الموت والحياة"),
    (75, 20, 30,  "dosari", "تلاوة خاشعة - كلا بل تحبون العاجلة"),
    (99, 2, 8,    "dosari", "تلاوة خاشعة - من سورة الزلزلة"),

    # --- 5. الشيخ ناصر القطامي ---
    (6, 59, 61,   "qatami", "تلاوة نجدية خاشعة - وعنده مفاتح الغيب"),
    (10, 61, 64,  "qatami", "تلاوة خاشعة - ألا إن أولياء الله لا خوف عليهم"),
    (18, 107, 110,"qatami", "تلاوة خاشعة - خواتيم سورة الكهف"),
    (27, 60, 62,  "qatami", "تلاوة خاشعة - أمن يجيب المضطر إذا دعاه"),
    (35, 29, 32,  "qatami", "تلاوة خاشعة - إن الذين يتلون كتاب الله"),
    (41, 30, 32,  "qatami", "تلاوة خاشعة - إن الذين قالوا ربنا الله ثم استقاموا"),
    (56, 88, 96,  "qatami", "تلاوة خاشعة - خواتيم سورة الواقعة"),
    (69, 19, 29,  "qatami", "تلاوة خاشعة - فأما من أوتي كتابه بيمينه"),
    (78, 31, 40,  "qatami", "تلاوة خاشعة - إن للمتقين مفازا"),
    (91, 2, 15,   "qatami", "تلاوة خاشعة - من سورة الشمس"),
]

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

BATCH_UPLOADERS = set()

os.makedirs(OUTPUT_DIR, exist_ok=True)


def strip_arabic_diacritics(text):
    """يزيل حركات التشكيل لتبسيط العناوين مثل اسم السورة في الترويسة."""
    return re.sub(r"[\u064B-\u065F\u0670]", "", text or "").strip()


def load_history():
    if GITHUB_TOKEN and GITHUB_REPO:
        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{HISTORY_FILE}"
        headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
        try:
            r = requests.get(url, headers=headers, timeout=15)
            if r.status_code == 200:
                content = base64.b64decode(r.json()["content"]).decode("utf-8")
                data = json.loads(content)
                with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                return data
            if r.status_code == 404:
                return {"used_ayahs": [], "used_video_ids": []}
            r.raise_for_status()
        except Exception as e:
            if os.path.exists(HISTORY_FILE):
                print(f"⚠️ تعذر جلب history.json من GitHub، سيتم استخدام النسخة المحلية: {e}")
                with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            raise RuntimeError(f"فشل جلب history.json من GitHub ولا توجد نسخة محلية؛ تم الإيقاف لحماية السجل: {e}")

    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"used_ayahs": [], "used_video_ids": []}


def save_history(history):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)

    if GITHUB_TOKEN and GITHUB_REPO:
        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{HISTORY_FILE}"
        headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
        get_res = requests.get(url, headers=headers, timeout=15)
        if get_res.status_code not in (200, 404):
            get_res.raise_for_status()
        sha = get_res.json().get("sha") if get_res.status_code == 200 else None

        encoded = base64.b64encode(json.dumps(history, ensure_ascii=False, indent=2).encode("utf-8")).decode("utf-8")
        payload = {"message": "Update history.json", "content": encoded}
        if sha:
            payload["sha"] = sha
        put_res = requests.put(url, headers=headers, json=payload, timeout=15)
        put_res.raise_for_status()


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


def decode_to_standard_wav(mp3_path, wav_path):
    """يحوّل ملف MP3 إلى WAV قياسي 44.1kHz لقياس المدة بدقة العينات ومنع أي انزياح زمني."""
    run_ffmpeg([
        "ffmpeg", "-y", "-i", mp3_path,
        "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
        wav_path
    ])
    return get_media_duration(wav_path)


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


def analyze_starting_quality(file_path, dur, reciter_id="minshawi"):
    """يفحص بداية ملف الآية لاكتشاف أي تلعثم أو تكرار كلمة مقطوعة في أول ثانيتين."""
    if dur < 2.2:
        return True

    noise_db = "-28dB" if reciter_id in ("dosari", "qatami") else "-33dB"
    cmd = [
        "ffmpeg", "-hide_banner", "-t", "2.0", "-i", file_path,
        "-af", f"silencedetect=noise={noise_db}:d=0.14",
        "-f", "null", "-"
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    err = res.stderr or ""
    starts = [float(x) for x in re.findall(r"silence_start:\s*([0-9.]+)", err)]

    for st in starts:
        if 0.18 <= st <= 1.85:
            return False
    return True


def analyze_ending_quality(file_path, dur, reciter_id="minshawi"):
    """يفحص نهاية الآية صوتياً مع مراعاة صدى الحرم للتسجيلات الحية."""
    noise_db = "-27dB" if reciter_id in ("dosari", "qatami") else "-33dB"
    cmd = [
        "ffmpeg", "-hide_banner", "-sseof", "-3.4", "-i", file_path,
        "-af", f"silencedetect=noise={noise_db}:d=0.16,volumedetect",
        "-f", "null", "-"
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    err = res.stderr or ""
    clip_len = min(3.4, dur)

    ends = [float(x) for x in re.findall(r"silence_end:\s*([0-9.]+)", err)]
    starts = [float(x) for x in re.findall(r"silence_start:\s*([0-9.]+)", err)]

    tail_silence = 0.0
    if ends and (clip_len - ends[-1]) <= 0.18:
        if starts and starts[-1] <= ends[-1]:
            tail_silence = max(0.16, ends[-1] - starts[-1])
        else:
            tail_silence = 0.24
    elif starts and len(starts) > len(ends) and (clip_len - starts[-1]) >= 0.16:
        tail_silence = clip_len - starts[-1]

    if tail_silence <= 0.0:
        return False, 0.0

    mean_m = re.search(r"mean_volume:\s*(-?[0-9.]+)\s*dB", err)
    max_m = re.search(r"max_volume:\s*(-?[0-9.]+)\s*dB", err)
    style_bonus = 0.0
    if mean_m and max_m:
        mean_v = float(mean_m.group(1))
        max_v = float(max_m.group(1))
        spread = max_v - mean_v
        if reciter_id in ("minshawi", "abdulbasit"):
            if mean_v > -23.0 and spread < 14.0:
                style_bonus = min(3.2, (14.0 - spread) * 0.28)
        elif reciter_id in ("dosari", "qatami"):
            if tail_silence >= 0.25 and mean_v > -26.0:
                style_bonus = min(3.0, tail_silence * 4.5)
        else:
            if tail_silence >= 0.22:
                style_bonus = 2.2

    cadence_score = min(4.0, tail_silence * 6.0) + style_bonus
    return True, cadence_score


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
    """يجلب الشرح الكامل من «المختصر في تفسير القرآن الكريم» وينظفه من أرقام الحواشي."""
    sources = [
        (f"https://quranenc.com/api/v1/translation/aya/arabic_mokhtasar/{surah}/{ayah}", lambda d: d.get("result", {}).get("translation", "")),
        (f"https://api.quran.com/api/v4/tafsirs/171/by_ayah/{surah}:{ayah}", lambda d: d.get("tafsir", {}).get("text", "")),
        (f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/ar.muyassar", lambda d: d.get("data", {}).get("text", "")),
    ]
    for url, extractor in sources:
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
            continue
    return ""


def split_tafsir_chunks(tafsir_text, max_lines=3, wrap_width=44):
    """يقسّم التفسير الكامل إلى شرائح متوازنة (حتى 3 أسطر للشريحة) دون حذف حرف واحد."""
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
    """يرسم لوحة الآية مع الحفاظ التام على التشكيل وإضافة ظل ناعم خلف الترويسة والتفسير."""
    src = Image.open(raw_png_path).convert("RGBA")
    _, _, _, a0 = src.getpixel((0, 0))

    if a0 == 0:
        _, _, _, alpha = src.split()
    else:
        gray = src.convert("L")
        alpha = gray.point(lambda p: 0 if p >= 248 else min(255, int((255 - p) * 1.15)))

    canvas_w, canvas_h = 1080, 1920
    safe_top = 295
    safe_bottom = 1340
    max_content_h = safe_bottom - safe_top

    tafsir_lines = textwrap.wrap(tafsir_chunk, width=44) if tafsir_chunk else []
    tafsir_font_size = 34
    line_height = 50
    tafsir_gap = 38 if tafsir_lines else 0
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
            fill=(0, 0, 0, 235),
            stroke_width=4,
            stroke_fill=(0, 0, 0, 235),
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
                fill=(0, 0, 0, 245),
                stroke_width=5,
                stroke_fill=(0, 0, 0, 245),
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
            fill=(242, 218, 160, 250),
            stroke_width=2,
            stroke_fill=(0, 0, 0, 225),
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
            stroke_fill=(0, 0, 0, 235),
            **kwargs
        )

    overlay_path = os.path.join(WORK_DIR, overlay_name)
    canvas.save(overlay_path)
    return overlay_path


def probe_exact_range(surah, start_ayah, end_ayah, profile_key, used_set):
    if start_ayah <= 1:
        return None
    os.makedirs(WORK_DIR, exist_ok=True)
    prof = RECITER_PROFILES[profile_key]
    base_audio_url = prof["url"]
    selected = []
    total_audio_dur = 0.0

    for ayah in range(start_ayah, end_ayah + 1):
        if ayah <= 1:
            return None
        key = f"{profile_key}:{surah}:{ayah}"
        if key in used_set:
            return None
        audio_url = f"{base_audio_url}/{surah:03d}{ayah:03d}.mp3"
        mp3_path = os.path.join(WORK_DIR, f"{profile_key}_{surah:03d}_{ayah:03d}.mp3")
        wav_path = os.path.join(WORK_DIR, f"{profile_key}_{surah:03d}_{ayah:03d}.wav")
        try:
            r = requests.get(audio_url, timeout=12)
            if r.status_code != 200:
                return None
            with open(mp3_path, "wb") as f:
                f.write(r.content)
            dur = decode_to_standard_wav(mp3_path, wav_path)
            if not analyze_starting_quality(wav_path, dur, prof["reciter_id"]):
                return None
            raw_img = fetch_and_validate_mushaf_png(surah, ayah)
            if not raw_img:
                return None
        except Exception:
            return None

        selected.append({"key": key, "ayah": ayah, "audio": wav_path, "raw_img": raw_img, "duration": dur})
        total_audio_dur += dur

    overlap_loss = max(0, len(selected) - 1) * AUDIO_XFADE_SEC
    final_dur = max(0.0, total_audio_dur - overlap_loss) + prof["pad_sec"]
    if selected and prof["min_sec"] <= final_dur <= prof["max_sec"]:
        return selected
    return None


def probe_timed_ayahs(surah, start_ayah, max_ayah_in_surah, profile_key, used_set):
    if start_ayah <= 1:
        return None
    os.makedirs(WORK_DIR, exist_ok=True)
    prof = RECITER_PROFILES[profile_key]
    base_audio_url = prof["url"]
    candidates = []
    total_audio_dur = 0.0

    for ayah in range(start_ayah, min(max_ayah_in_surah, start_ayah + 16) + 1):
        if ayah <= 1:
            break
        key = f"{profile_key}:{surah}:{ayah}"
        if key in used_set:
            break

        audio_url = f"{base_audio_url}/{surah:03d}{ayah:03d}.mp3"
        mp3_path = os.path.join(WORK_DIR, f"{profile_key}_{surah:03d}_{ayah:03d}.mp3")
        wav_path = os.path.join(WORK_DIR, f"{profile_key}_{surah:03d}_{ayah:03d}.wav")
        try:
            r = requests.get(audio_url, timeout=12)
            if r.status_code != 200:
                break
            with open(mp3_path, "wb") as f:
                f.write(r.content)
            dur = decode_to_standard_wav(mp3_path, wav_path)
            if not analyze_starting_quality(wav_path, dur, prof["reciter_id"]):
                break
            raw_img = fetch_and_validate_mushaf_png(surah, ayah)
            if not raw_img:
                break
        except Exception:
            break

        next_overlap = len(candidates) * AUDIO_XFADE_SEC
        if (total_audio_dur + dur - next_overlap) + prof["pad_sec"] <= prof["max_sec"]:
            is_end_of_surah = (ayah == max_ayah_in_surah)
            clean_stop, cadence_score = analyze_ending_quality(wav_path, dur, prof["reciter_id"])
            if is_end_of_surah:
                clean_stop = True
                cadence_score = max(cadence_score, 5.5)
            candidates.append({
                "key": key,
                "ayah": ayah,
                "audio": wav_path,
                "raw_img": raw_img,
                "duration": dur,
                "clean_stop": clean_stop,
                "cadence_score": cadence_score
            })
            total_audio_dur += dur
        else:
            break

    best_idx = None
    best_score = -1.0

    for idx in range(len(candidates)):
        raw_sum = sum(x["duration"] for x in candidates[:idx + 1])
        cur_dur = (raw_sum - idx * AUDIO_XFADE_SEC) + prof["pad_sec"]
        cand = candidates[idx]
        if prof["min_sec"] <= cur_dur <= prof["max_sec"] and cand["clean_stop"]:
            if cur_dur <= prof["ideal_max_sec"]:
                brevity_bonus = 3.2
            elif cur_dur <= prof["ideal_max_sec"] + 14.0:
                brevity_bonus = 1.6
            else:
                brevity_bonus = 0.0

            total_score = cand["cadence_score"] + brevity_bonus
            if total_score > best_score:
                best_score = total_score
                best_idx = idx

    if best_idx is not None:
        return candidates[:best_idx + 1]

    return None


def attach_visuals(surah, surah_name, reciter_name, timed_items):
    """يجهّز لوحات المصحف والتفسير المتزامن جملةً بجملة مع تلاشي بصري مطابق للتداخل الصوتي."""
    start_a = timed_items[0]["ayah"]
    end_a = timed_items[-1]["ayah"]
    ayah_label = f"الآية {start_a}" if start_a == end_a else f"الآيات ({start_a} - {end_a})"
    clean_surah_name = strip_arabic_diacritics(surah_name)
    doc_header = f"{clean_surah_name} | {ayah_label}  •  {reciter_name}"

    num_items = len(timed_items)
    xfade_a = AUDIO_XFADE_SEC if (num_items > 1 and all(x["duration"] > 1.0 for x in timed_items)) else 0.0

    ayah_spans = []
    cursor = 0.0
    for idx, item in enumerate(timed_items):
        s_t = 0.0 if idx == 0 else cursor - xfade_a
        e_t = s_t + item["duration"]
        ayah_spans.append((s_t, e_t))
        cursor = e_t

    visual_segments = []
    for idx, item in enumerate(timed_items):
        ayah = item["ayah"]
        s_t, e_t = ayah_spans[idx]
        span_dur = e_t - s_t
        raw_img_path = item["raw_img"]

        in_fade = xfade_a if idx > 0 else 0.25
        out_fade = xfade_a if idx < num_items - 1 else 0.0

        tafsir_text = fetch_tafsir(surah, ayah)
        chunks = split_tafsir_chunks(tafsir_text, max_lines=3, wrap_width=44)

        if not chunks:
            ov = prepare_mushaf_overlay(
                raw_img_path, f"overlay_a{ayah}_c0.png",
                tafsir_chunk="", doc_header=doc_header
            )
            visual_segments.append({
                "overlay": ov,
                "start_t": s_t,
                "end_t": e_t,
                "fade_in": in_fade,
                "fade_out": out_fade
            })
        else:
            num_c = len(chunks)
            chunk_ov = 0.16 if (num_c > 1 and span_dur > num_c * 0.9) else 0.0
            weights = [max(8, len(c)) for c in chunks]
            total_w = sum(weights)
            effective_total = span_dur + (num_c - 1) * chunk_ov
            chunk_durs = [effective_total * (w / total_w) for w in weights]

            c_cursor = s_t
            for c_idx, (chunk_text, c_dur) in enumerate(zip(chunks, chunk_durs)):
                ov = prepare_mushaf_overlay(
                    raw_img_path, f"overlay_a{ayah}_c{c_idx}.png",
                    tafsir_chunk=chunk_text, doc_header=doc_header
                )
                c_start = s_t if c_idx == 0 else c_cursor - chunk_ov
                c_end = e_t if c_idx == num_c - 1 else (c_start + c_dur)
                c_in = in_fade if c_idx == 0 else chunk_ov
                c_out = out_fade if c_idx == num_c - 1 else chunk_ov
                visual_segments.append({
                    "overlay": ov,
                    "start_t": c_start,
                    "end_t": c_end,
                    "fade_in": c_in,
                    "fade_out": c_out
                })
                c_cursor = c_end

    return visual_segments, xfade_a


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
    """يسحب 2 إلى 3 مشاهد طبيعة مختلفة لتتلاشى في بعضها بهدوء دون أي تكرار."""
    if not PIXABAY_API_KEY:
        raise RuntimeError("متغير PIXABAY_API_KEY غير مضبوط في إعدادات السيرفر.")

    queries = list(BG_QUERIES)
    random.shuffle(queries)
    used_vids = set(history["used_video_ids"])
    local_uploaders = set(BATCH_UPLOADERS)

    selected_clips = []
    covered_dur = 0.0
    needed_dur = target_duration + 1.5

    for min_dur in (12, 8):
        for query in queries:
            if covered_dur >= needed_dur or len(selected_clips) >= 4:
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
            resp = requests.get(url, params=params, timeout=15)
            resp.raise_for_status()
            hits = resp.json().get("hits", [])

            if not hits:
                params["page"] = 1
                resp = requests.get(url, params=params, timeout=15)
                resp.raise_for_status()
                hits = resp.json().get("hits", [])

            random.shuffle(hits)
            ordered_hits = sorted(
                hits,
                key=lambda h: 0 if get_valid_video_url(h.get("videos", {}))[2] > get_valid_video_url(h.get("videos", {}))[1] else 1
            )

            for hit in ordered_hits:
                if covered_dur >= needed_dur or len(selected_clips) >= 4:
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
                        r.raise_for_status()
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

    if not selected_clips:
        if allow_reset and history["used_video_ids"]:
            print("🔄 تم استخدام جميع خلفيات Pixabay المتاحة، جاري تجديد القائمة تلقائياً...")
            history["used_video_ids"] = []
            save_history(history)
            return fetch_nature_backgrounds(history, target_duration, allow_reset=False)
        raise RuntimeError("لم يتم العثور على خلفيات طبيعية مناسبة في Pixabay.")

    BATCH_UPLOADERS.update(local_uploaders)
    return selected_clips


def render_video(surah_num, surah_name, timed_items, visual_data, profile_key, history, label=""):
    prof = RECITER_PROFILES[profile_key]
    start_ayah = timed_items[0]["ayah"]
    end_ayah = timed_items[-1]["ayah"]
    display_label = label or ("تلاوة مجودة خاشعة" if "mujawwad" in profile_key else "تلاوة مرتلة خاشعة")

    visual_segments, xfade_a = visual_data
    audio_end_t = visual_segments[-1]["end_t"]

    pad_s = prof["pad_sec"]
    total_video_dur = min(prof["max_sec"], audio_end_t + pad_s)
    fade_start = max(0.0, total_video_dur - 1.0)
    afade_start = max(0.0, total_video_dur - 0.85)

    bg_clips = fetch_nature_backgrounds(history, total_video_dur)
    num_bg = len(bg_clips)
    num_segs = len(visual_segments)
    num_ayahs = len(timed_items)

    output_filename = f"{profile_key}_s{surah_num}_a{start_ayah}_{end_ayah}.mp4"
    output_path = os.path.join(OUTPUT_DIR, output_filename)

    cmd = ["ffmpeg", "-y"]
    for clip in bg_clips:
        cmd.extend(["-i", clip["path"]])
    for idx, seg in enumerate(visual_segments):
        seg_end_bound = (total_video_dur if idx == num_segs - 1 else seg["end_t"]) + 0.1
        cmd.extend(["-loop", "1", "-framerate", "30", "-t", f"{seg_end_bound:.3f}", "-i", seg["overlay"]])
    for item in timed_items:
        cmd.extend(["-i", item["audio"]])

    filter_parts = []
    for i in range(num_bg):
        filter_parts.append(
            f"[{i}:v]setpts={BG_SLOW_FACTOR:.2f}*PTS,fps=30,"
            f"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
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
        f"[{cur_bg}]tpad=stop_mode=clone:stop_duration=6,eq=brightness=-0.27:saturation=1.08[bg]"
    )

    last_v = "bg"
    for idx, seg in enumerate(visual_segments):
        next_v = f"v{idx}"
        ov_lbl = f"ov_{idx}"
        img_input = num_bg + idx
        start_t = seg["start_t"]
        effective_end = total_video_dur if idx == num_segs - 1 else seg["end_t"]

        ov_chain = [f"[{img_input}:v]format=rgba"]
        if seg["fade_in"] > 0.01:
            ov_chain.append(f"fade=t=in:st={start_t:.3f}:d={seg['fade_in']:.3f}:alpha=1")
        if seg["fade_out"] > 0.01 and idx < num_segs - 1:
            fo_start = max(start_t, effective_end - seg["fade_out"])
            ov_chain.append(f"fade=t=out:st={fo_start:.3f}:d={seg['fade_out']:.3f}:alpha=1")

        filter_parts.append(f"{','.join(ov_chain)}[{ov_lbl}]")
        filter_parts.append(
            f"[{last_v}][{ov_lbl}]overlay=0:0:enable='between(t,{start_t:.3f},{effective_end:.3f})'[{next_v}]"
        )
        last_v = next_v

    filter_parts.append(f"[{last_v}]fade=t=out:st={fade_start:.3f}:d=1.0[vout]")

    audio_start_idx = num_bg + num_segs
    if num_ayahs == 1 or xfade_a <= 0.01:
        a_concat_inputs = "".join(f"[{audio_start_idx + i}:a]" for i in range(num_ayahs))
        filter_parts.append(
            f"{a_concat_inputs}concat=n={num_ayahs}:v=0:a=1[raw_a]"
        )
    else:
        cur_a = f"{audio_start_idx}:a"
        for i in range(1, num_ayahs):
            next_in = f"{audio_start_idx + i}:a"
            out_a = "raw_a" if i == num_ayahs - 1 else f"axf_{i}"
            filter_parts.append(
                f"[{cur_a}][{next_in}]acrossfade=d={xfade_a:.2f}:c1=qsin:c2=qsin[{out_a}]"
            )
            cur_a = out_a

    filter_parts.append(
        f"[raw_a]{prof['echo']},loudnorm=I=-14:TP=-1.5:LRA=11,apad=pad_dur={pad_s:.2f},afade=t=out:st={afade_start:.3f}:d=0.85[aout]"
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
        output_path
    ])

    run_ffmpeg(cmd)

    max_bytes = 48 * 1024 * 1024
    if os.path.getsize(output_path) > max_bytes:
        target_v_kbps = max(1200, int((44 * 1024 * 8) / total_video_dur) - 192)
        compressed_path = os.path.join(WORK_DIR, "compressed.mp4")
        run_ffmpeg([
            "ffmpeg", "-y", "-i", output_path,
            "-c:v", "libx264", "-b:v", f"{target_v_kbps}k",
            "-maxrate", f"{target_v_kbps}k", "-bufsize", f"{target_v_kbps * 2}k",
            "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-c:a", "copy", compressed_path
        ])
        shutil.move(compressed_path, output_path)

    for item in timed_items:
        history["used_ayahs"].append(item["key"])
    for clip in bg_clips:
        history["used_video_ids"].append(clip["id"])
    save_history(history)

    clean_surah_name = strip_arabic_diacritics(surah_name)
    tags_str = " ".join(prof["hashtags"][:5])
    caption = (
        f"تلاوة خاشعة بصوت {prof['reciter_name']} 🤍\n"
        f"📖 {clean_surah_name} | الآيات ({start_ayah} - {end_ayah})\n\n"
        f"{tags_str}"
    )

    return {
        "id": f"{profile_key}_s{surah_num}_a{start_ayah}_{end_ayah}",
        "file_path": output_path,
        "reciter_id": prof["reciter_id"],
        "reciter_name": prof["reciter_name"],
        "reciter_short": prof["short_name"],
        "surah_name": clean_surah_name,
        "ayah_range": f"{start_ayah}-{end_ayah}",
        "style": display_label,
        "duration": round(total_video_dur, 1),
        "caption": caption,
        "status": "pending"
    }


def is_profile_online(profile_key):
    url = f"{RECITER_PROFILES[profile_key]['url']}/001001.mp3"
    try:
        r = requests.head(url, timeout=8)
        return r.status_code == 200
    except Exception:
        return False


def select_and_build_clip(surahs_map, surahs_list, history, target_reciter, allow_reset=True):
    used_set = set(history["used_ayahs"])

    reciter_profiles = [
        k for k, v in RECITER_PROFILES.items()
        if v["reciter_id"] == target_reciter and is_profile_online(k)
    ]
    if not reciter_profiles:
        raise RuntimeError(f"مصدر الصوت غير متاح حالياً للقارئ: {target_reciter}")

    reciter_gems = [
        g for g in CURATED_GEMS
        if g[3] in reciter_profiles
        and g[1] >= 2
        and f"{g[3]}:{g[0]}:{g[1]}" not in used_set
    ]
    random.shuffle(reciter_gems)

    for surah_num, start_ayah, end_ayah, profile_key, label in reciter_gems:
        if os.path.exists(WORK_DIR):
            shutil.rmtree(WORK_DIR)
        os.makedirs(WORK_DIR, exist_ok=True)

        timed = probe_exact_range(surah_num, start_ayah, end_ayah, profile_key, used_set)
        if timed:
            surah_name = surahs_map[surah_num]["name"]
            reciter_name = RECITER_PROFILES[profile_key]["reciter_name"]
            visual_data = attach_visuals(surah_num, surah_name, reciter_name, timed)
            return render_video(
                surah_num, surah_name,
                timed, visual_data, profile_key, history, label=label
            )

    random.shuffle(reciter_profiles)
    all_surahs = [s for s in surahs_list if s["numberOfAyahs"] >= 3]
    random.shuffle(all_surahs)
    attempts = 0

    for s_info in all_surahs:
        surah_num = s_info["number"]
        max_ayahs = s_info["numberOfAyahs"]
        candidate_starts = list(range(2, max_ayahs + 1))
        random.shuffle(candidate_starts)

        for start_ayah in candidate_starts[:4]:
            for profile_key in reciter_profiles:
                if f"{profile_key}:{surah_num}:{start_ayah}" in used_set:
                    continue
                attempts += 1
                if attempts > 25:
                    break
                if os.path.exists(WORK_DIR):
                    shutil.rmtree(WORK_DIR)
                os.makedirs(WORK_DIR, exist_ok=True)

                timed = probe_timed_ayahs(surah_num, start_ayah, max_ayahs, profile_key, used_set)
                if timed:
                    surah_name = s_info["name"]
                    reciter_name = RECITER_PROFILES[profile_key]["reciter_name"]
                    visual_data = attach_visuals(surah_num, surah_name, reciter_name, timed)
                    return render_video(
                        surah_num, surah_name,
                        timed, visual_data, profile_key, history
                    )
            if attempts > 25:
                break
        if attempts > 25:
            break

    if allow_reset and history["used_ayahs"]:
        print("🔄 اكتملت الدورة! جاري تجديد السجل تلقائياً...")
        history["used_ayahs"] = []
        save_history(history)
        return select_and_build_clip(surahs_map, surahs_list, history, target_reciter, allow_reset=False)

    raise RuntimeError(f"تعذر توليد مقطع جديد للقارئ: {target_reciter}")


def run_daily_batch():
    if not features.check("raqm"):
        raise RuntimeError("دعم تشكيل العربية (libraqm) غير متوفر في Pillow؛ تم الإيقاف لمنع تقطع نص التفسير.")

    surahs_list = requests.get("https://api.alquran.cloud/v1/surah", timeout=15).json()["data"]
    surahs_map = {s["number"]: s for s in surahs_list}

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    history = load_history()
    BATCH_UPLOADERS.clear()
    batch = []

    for idx, reciter_id in enumerate(DAILY_SLOTS[:DAILY_LIMIT], start=1):
        print(f"⏳ [{idx}/{DAILY_LIMIT}] جاري تجهيز تلاوة: {reciter_id}...")
        try:
            clip_info = select_and_build_clip(surahs_map, surahs_list, history, reciter_id)
            batch.append(clip_info)
            with open(BATCH_FILE, "w", encoding="utf-8") as f:
                json.dump(batch, f, ensure_ascii=False, indent=2)
            print(f"✅ [{idx}/{DAILY_LIMIT}] {clip_info['reciter_short']} -> {clip_info['file_path']} ({clip_info['duration']}s)")
        except Exception as e:
            print(f"❌ فشل مقطع {reciter_id}: {e}")
            continue

    if batch:
        active_files = {os.path.basename(x["file_path"]) for x in batch}
        for fname in os.listdir(OUTPUT_DIR):
            fp = os.path.join(OUTPUT_DIR, fname)
            if os.path.isfile(fp) and fname not in active_files:
                try:
                    os.remove(fp)
                except OSError:
                    pass
    else:
        raise RuntimeError("فشل توليد جميع المقاطع في هذه الدفعة؛ تم الإبقاء على فيديوهات الدفعة السابقة.")

    if os.path.exists(WORK_DIR):
        shutil.rmtree(WORK_DIR)

    print(f"🎉 اكتملت الدفعة بنجاح ({len(batch)}/{DAILY_LIMIT})!")


if __name__ == "__main__":
    run_daily_batch()
