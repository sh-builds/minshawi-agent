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
    """يحوّل ملف MP3 إلى WAV قياسي 44.1kHz لقياس المدة بدقة العينات دون المساس بالصوت."""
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
    tafsir_block_h = (len