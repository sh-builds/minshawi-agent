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
INTER_AYAH_GAP = 0.0      # تواصل مباشر بين الآيات دون إضافة أي صمت مصطنع

TARGET_MIN_SEC = 40.0     # بداية البحث عن قفلة مريحة
TARGET_MAX_SEC = 75.0     # السقف الطبيعي للمقطع (دقيقة و15 ثانية)
HARD_MAX_SEC = 90.0       # سقف الحالة الخاصة عند البحث عن قفلة مريحة بعد 75 ثانية
SHORT_SURAH_MAX_AYAHS = 15  # السور القصيرة تُؤخذ كاملة أو تُترك كاملة
MAX_MUSHAF_ASPECT = 1.25  # يشمل الآيات المتوسطة والطويلة (مثل آية الكرسي) ويستبعد العملاقة جداً

WATERMARK_TEXT = ""
WORK_DIR = "temp_build"
OUTPUT_DIR = "daily_videos"
HISTORY_FILE = "history.json"
BATCH_FILE = "pending_batch.json"

# مقاطع وقفلات مشهورة ومحبوبة (سورة، آية البداية، آية النهاية المقترحة)
FAMOUS_PASSAGES = [
    (2, 255, 255), (2, 284, 286), (3, 26, 27), (3, 190, 194),
    (18, 107, 110), (23, 1, 11), (23, 115, 118), (25, 63, 77),
    (31, 12, 19), (36, 55, 58), (36, 77, 83), (39, 53, 55),
    (39, 73, 75), (48, 27, 29), (55, 26, 28), (55, 60, 78),
    (59, 18, 24), (67, 1, 5), (67, 28, 30), (70, 11, 14),
    (78, 31, 40), (87, 14, 19), (89, 27, 30),
    (93, 1, 11), (94, 1, 8), (95, 1, 8), (97, 1, 5),
    (99, 1, 8), (103, 1, 3), (107, 1, 7), (112, 1, 4),
]

# سور ومقاطع يشتهر بها كل قارئ لإعطائها أولوية ذكية
RECITER_SIGNATURE_SURAHS = {
    "minshawi": {36, 59, 55, 76, 89, 50, 54, 31, 93, 99},
    "abdulbasit": {12, 19, 81, 82, 89, 91, 93, 97, 90, 112},
    "husary": {2, 3, 67, 18, 73, 55, 99, 103},
    "dosari": {23, 25, 70, 69, 75, 40, 14, 36, 89},
    "qatami": {20, 21, 24, 19, 39, 67, 70, 78},
    "alafasy": {18, 19, 36, 55, 56, 67, 78, 87, 93, 112},
    "muaiqly": {2, 3, 18, 24, 36, 55, 67, 75, 89, 97},
    "ghamdi": {18, 32, 36, 44, 55, 56, 67, 71, 78, 93},
    "shuraim": {3, 9, 17, 25, 39, 50, 59, 67, 81, 88},
    "sudais": {2, 12, 14, 18, 23, 39, 55, 67, 87, 103},
    "ayyoub": {3, 12, 19, 20, 36, 55, 67, 73, 89, 93},
    "hudhaify": {2, 6, 16, 18, 36, 48, 55, 67, 78, 99},
    "abbad": {13, 18, 25, 36, 50, 55, 56, 67, 75, 89},
    "ajmi": {18, 19, 25, 36, 55, 67, 69, 75, 85, 89},
    "basfar": {2, 18, 31, 36, 55, 67, 73, 87, 93, 112},
}

# كلمات وصل في بداية الآية التالية تمنع الوقف قبلها إلا عند نهاية ركوع أو وقف لازم
DEPENDENT_NEXT_STARTS = {
    "الذي", "الذين", "التي", "اللاتي", "اللائي",
    "ومن", "ثم", "فذلك", "الا", "كي", "لكي", "لئلا", "حتى", "بل", "لكن"
}

# ملفات موثّق أنها تحتوي تداخلاً صوتياً في المصدر فيتم تجاوزها تلقائياً
KNOWN_WRONG_AYAH_FILES = {
    ("minshawi_mujawwad", 16, 73),
    ("minshawi_mujawwad", 26, 207),
}

# موضع نهاية البسملة الموثّق يدوياً (ويُستكمل من basmala_map.json بدقة 100%)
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

RECITER_PROFILES = {
    "minshawi_mujawwad": {
        "reciter_id": "minshawi",
        "reciter_name": "الشيخ محمد صديق المنشاوي",
        "short_name": "المنشاوي",
        "url": "https://everyayah.com/data/Minshawy_Mujawwad_192kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.2,
        "echo": "aecho=0.85:0.90:55:0.22",
        "hashtags": ["#قرآن", "#المنشاوي", "#المنشاوي_مجود", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "minshawi_murattal": {
        "reciter_id": "minshawi",
        "reciter_name": "الشيخ محمد صديق المنشاوي",
        "short_name": "المنشاوي",
        "url": "https://everyayah.com/data/Minshawy_Murattal_128kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.85:0.90:50:0.20",
        "hashtags": ["#قرآن", "#المنشاوي", "#تلاوات_خاشعة", "#راحة_نفسية", "#القرآن_الكريم"]
    },
    "abdulbasit_mujawwad": {
        "reciter_id": "abdulbasit",
        "reciter_name": "الشيخ عبد الباسط عبد الصمد",
        "short_name": "عبد الباسط",
        "url": "https://everyayah.com/data/Abdul_Basit_Mujawwad_128kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.2,
        "echo": "aecho=0.88:0.92:45:0.14",
        "hashtags": ["#قرآن", "#عبدالباسط_عبدالصمد", "#تلاوات_خاشعة", "#حنجرة_ذهبية", "#القرآن_الكريم"]
    },
    "abdulbasit_murattal": {
        "reciter_id": "abdulbasit",
        "reciter_name": "الشيخ عبد الباسط عبد الصمد",
        "short_name": "عبد الباسط",
        "url": "https://everyayah.com/data/Abdul_Basit_Murattal_192kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.88:0.92:45:0.15",
        "hashtags": ["#قرآن", "#عبدالباسط_عبدالصمد", "#تلاوات_خاشعة", "#القرآن_الكريم", "#سكينة"]
    },
    "husary_mujawwad": {
        "reciter_id": "husary",
        "reciter_name": "الشيخ محمود خليل الحصري",
        "short_name": "الحصري",
        "url": "https://everyayah.com/data/Husary_128kbps_Mujawwad",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.88:0.92:42:0.13",
        "hashtags": ["#قرآن", "#الحصري", "#محمود_خليل_الحصري", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "husary_murattal": {
        "reciter_id": "husary",
        "reciter_name": "الشيخ محمود خليل الحصري",
        "short_name": "الحصري",
        "url": "https://everyayah.com/data/Husary_128kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.88:0.92:40:0.13",
        "hashtags": ["#قرآن", "#الحصري", "#محمود_خليل_الحصري", "#تلاوة_هادئة", "#القرآن_الكريم"]
    },
    "dosari": {
        "reciter_id": "dosari",
        "reciter_name": "الشيخ ياسر الدوسري",
        "short_name": "الدوسري",
        "url": "https://everyayah.com/data/Yasser_Ad-Dussary_128kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.2,
        "echo": "aecho=0.84:0.88:62:0.24",
        "hashtags": ["#قرآن", "#ياسر_الدوسري", "#الشيخ_ياسر_الدوسري", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "qatami": {
        "reciter_id": "qatami",
        "reciter_name": "الشيخ ناصر القطامي",
        "short_name": "القطامي",
        "url": "https://everyayah.com/data/Nasser_Alqatami_128kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.2,
        "echo": "aecho=0.85:0.90:58:0.22",
        "hashtags": ["#قرآن", "#ناصر_القطامي", "#الشيخ_ناصر_القطامي", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    # الموجة الثانية (قراء بختمات كاملة للمصحف)
    "alafasy": {
        "reciter_id": "alafasy",
        "reciter_name": "الشيخ مشاري بن راشد العفاسي",
        "short_name": "العفاسي",
        "url": "https://everyayah.com/data/Alafasy_128kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.86:0.90:52:0.18",
        "hashtags": ["#قرآن", "#مشاري_العفاسي", "#العفاسي", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "muaiqly": {
        "reciter_id": "muaiqly",
        "reciter_name": "الشيخ ماهر المعيقلي",
        "short_name": "المعيقلي",
        "url": "https://everyayah.com/data/MaherAlMuaiqly128kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.85:0.90:55:0.20",
        "hashtags": ["#قرآن", "#ماهر_المعيقلي", "#المعيقلي", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "ghamdi": {
        "reciter_id": "ghamdi",
        "reciter_name": "الشيخ سعد الغامدي",
        "short_name": "الغامدي",
        "url": "https://everyayah.com/data/Ghamadi_40kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.87:0.91:48:0.16",
        "hashtags": ["#قرآن", "#سعد_الغامدي", "#الغامدي", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "shuraim": {
        "reciter_id": "shuraim",
        "reciter_name": "الشيخ سعود الشريم",
        "short_name": "الشريم",
        "url": "https://everyayah.com/data/Saood_ash-Shuraym_128kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.86:0.90:52:0.18",
        "hashtags": ["#قرآن", "#سعود_الشريم", "#الشريم", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "sudais": {
        "reciter_id": "sudais",
        "reciter_name": "الشيخ عبد الرحمن السديس",
        "short_name": "السديس",
        "url": "https://everyayah.com/data/Abdurrahmaan_As-Sudais_192kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.86:0.90:52:0.18",
        "hashtags": ["#قرآن", "#عبدالرحمن_السديس", "#السديس", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    # الموجة الثالثة (قراء بختمات كاملة للمصحف)
    "ayyoub": {
        "reciter_id": "ayyoub",
        "reciter_name": "الشيخ محمد أيوب",
        "short_name": "محمد أيوب",
        "url": "https://everyayah.com/data/Muhammad_Ayyoub_128kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.87:0.91:48:0.16",
        "hashtags": ["#قرآن", "#محمد_أيوب", "#الشيخ_محمد_أيوب", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "hudhaify": {
        "reciter_id": "hudhaify",
        "reciter_name": "الشيخ علي الحذيفي",
        "short_name": "الحذيفي",
        "url": "https://everyayah.com/data/Hudhaify_128kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.88:0.92:44:0.14",
        "hashtags": ["#قرآن", "#علي_الحذيفي", "#الحذيفي", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "abbad": {
        "reciter_id": "abbad",
        "reciter_name": "الشيخ فارس عباد",
        "short_name": "فارس عباد",
        "url": "https://everyayah.com/data/Fares_Abbad_64kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.86:0.90:52:0.18",
        "hashtags": ["#قرآن", "#فارس_عباد", "#الشيخ_فارس_عباد", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "ajmi": {
        "reciter_id": "ajmi",
        "reciter_name": "الشيخ أحمد بن علي العجمي",
        "short_name": "العجمي",
        "url": "https://everyayah.com/data/ahmed_ibn_ali_al_ajamy_128kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.85:0.90:55:0.20",
        "hashtags": ["#قرآن", "#أحمد_العجمي", "#العجمي", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
    "basfar": {
        "reciter_id": "basfar",
        "reciter_name": "الشيخ عبد الله بصفر",
        "short_name": "بصفر",
        "url": "https://everyayah.com/data/Abdullah_Basfar_192kbps",
        "min_sec": TARGET_MIN_SEC,
        "target_max_sec": TARGET_MAX_SEC,
        "max_sec": HARD_MAX_SEC,
        "pad_sec": 1.1,
        "echo": "aecho=0.87:0.91:48:0.16",
        "hashtags": ["#قرآن", "#عبدالله_بصفر", "#بصفر", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    },
}

# موجات القراء الخمسة اليوميين (تنتقل تلقائياً للموجة التالية بعد ختم المصحف)
RECITER_WAVES = [
    ["husary", "abdulbasit", "qatami", "minshawi", "dosari"],
    ["alafasy", "muaiqly", "ghamdi", "shuraim", "sudais"],
    ["ayyoub", "hudhaify", "abbad", "ajmi", "basfar"],
]
DAILY_SLOTS = RECITER_WAVES[0]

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
MISSING_PROFILE_SURAHS = set()
SURAH_META_CACHE = {}
BASMALA_MAP_CACHE = None
os.makedirs(OUTPUT_DIR, exist_ok=True)


def strip_arabic_diacritics(text):
    """يزيل حركات التشكيل ويستبدل ألف الوصل (ٱ) بألف عادية لتوافق خط Tajawal."""
    cleaned = (text or "").replace("ٱ", "ا")
    return re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED]", "", cleaned).strip()


def get_surah_uthmani_meta(surah_num):
    """يجلب نص السورة بالرسم العثماني مع علامات الوقف وأرقام الأركاع ويخزّنها مؤقتاً."""
    if surah_num in SURAH_META_CACHE:
        return SURAH_META_CACHE[surah_num]

    url = f"https://api.alquran.cloud/v1/surah/{surah_num}/quran-uthmani"
    r = requests.get(url, timeout=15)
    r.raise_for_status()
    payload = r.json()
    ayahs_raw = payload.get("data", {}).get("ayahs", [])
    by_num = {}
    for a in ayahs_raw:
        num = a.get("numberInSurah")
        raw_txt = a.get("text", "")
        clean_txt = strip_arabic_diacritics(raw_txt)
        words = [w for w in clean_txt.split() if w]
        by_num[num] = {
            "text": raw_txt,
            "clean_text": clean_txt,
            "words": words,
            "word_count": max(1, len(words)),
            "ruku": a.get("ruku", 0),
        }
    SURAH_META_CACHE[surah_num] = by_num
    return by_num


def evaluate_ending_comfort(surah_num, ayah_num, max_ayah_in_surah, surah_meta, selected_so_far, profile_key):
    """يقيّم مدى راحة القفلة عند هذه الآية (نصياً، موضوعياً، وصوتياً)."""
    if ayah_num == max_ayah_in_surah:
        return True, 100, "end_of_surah"

    remaining_to_end = max_ayah_in_surah - ayah_num
    if remaining_to_end <= 2:
        return False, -100, "too_close_to_surah_end"

    cur_meta = surah_meta.get(ayah_num, {})
    next_meta = surah_meta.get(ayah_num + 1, {})
    raw_text = cur_meta.get("text", "")

    tail_chars = raw_text[-6:]
    if "\u06D9" in tail_chars:
        return False, -80, "forbidden_waqf_la"

    is_ruku_end = bool(cur_meta.get("ruku") and next_meta.get("ruku") and cur_meta["ruku"] != next_meta["ruku"])
    has_strong_waqf = any(ch in tail_chars for ch in ("\u06D8", "\u06D7", "\u06D6", "\u06DA"))

    next_words = next_meta.get("words", [])
    next_first = next_words[0] if next_words else ""
    if next_first in DEPENDENT_NEXT_STARTS and not is_ruku_end and "\u06D8" not in tail_chars:
        return False, -60, f"connected_next_ayah:{next_first}"

    cur_item = selected_so_far[-1]
    spw = cur_item["sec_per_word"]
    trailing_rest = cur_item["trailing_rest"]
    avg_spw = sum(x["sec_per_word"] for x in selected_so_far) / len(selected_so_far)

    is_mujawwad = "mujawwad" in profile_key
    min_calm_spw = 1.45 if is_mujawwad else 0.88

    if spw < min_calm_spw and trailing_rest < 0.30 and not is_ruku_end and not has_strong_waqf:
        return False, -30, "fast_momentum"

    score = 0
    if is_ruku_end:
        score += 45
    if has_strong_waqf:
        score += 25
    if trailing_rest >= 0.32:
        score += 20
    if spw >= avg_spw * 0.96:
        score += 15
    if any(s == surah_num and e == ayah_num for (s, _, e) in FAMOUS_PASSAGES):
        score += 40

    is_comfortable = score >= 20
    return is_comfortable, score, f"score:{score}"


def detect_basmala_split(surah, profile_key, wav_path=None, total_dur=0.0):
    """يقرأ موضع نهاية البسملة الموثّق صوتياً من basmala_map.json بدقة 100%."""
    global BASMALA_MAP_CACHE
    if surah in (1, 9):
        return 0.0
    if (profile_key, surah) in BASMALA_SPLIT:
        return BASMALA_SPLIT[(profile_key, surah)]

    if BASMALA_MAP_CACHE is None:
        if os.path.exists("basmala_map.json"):
            with open("basmala_map.json", "r", encoding="utf-8") as f:
                BASMALA_MAP_CACHE = json.load(f)
        else:
            BASMALA_MAP_CACHE = {}

    map_key = f"{profile_key}:{surah}"
    if map_key in BASMALA_MAP_CACHE:
        return float(BASMALA_MAP_CACHE[map_key])

    return 0.0


def trim_trailing_breath(wav_path):
    """يقص بداية الآية التالية أو شهقة النفس المتسربة بعد وقفة النهاية مع حماية الحروف الساكنة الخفيفة."""
    total_dur = get_media_duration(wav_path)
    if total_dur <= 3.0:
        return total_dur

    cmd = [
        "ffmpeg", "-hide_banner", "-i", wav_path,
        "-af", "silencedetect=noise=-38dB:d=0.13",
        "-f", "null", "-"
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    starts = [float(x) for x in re.findall(r"silence_start:\s*([0-9.]+)", res.stderr or "")]
    ends = [float(x) for x in re.findall(r"silence_end:\s*([0-9.]+)", res.stderr or "")]

    for s_t, e_t in reversed(list(zip(starts, ends))):
        tail_after_pause = total_dur - e_t
        if (total_dur - s_t) <= 2.2 and 0.04 <= tail_after_pause <= 1.8:
            vol_cmd = [
                "ffmpeg", "-hide_banner", "-ss", f"{e_t:.3f}", "-i", wav_path,
                "-af", "volumedetect", "-f", "null", "-"
            ]
            vol_res = subprocess.run(vol_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            m_vol = re.search(r"max_volume:\s*([-\d.]+)\s*dB", vol_res.stderr or "")
            max_vol = float(m_vol.group(1)) if m_vol else -99.0

            # قص فقط إذا كان ما بعد الوقفة مقطعاً صوتياً متسرباً أو شهقة عالية (> -33dB)
            if max_vol > -33.0:
                cut_at = round(min(e_t - 0.01, s_t + 0.10), 3)
                if cut_at <= s_t:
                    cut_at = round((s_t + e_t) / 2.0, 3)
                fade_st = max(0.0, cut_at - 0.08)
                clean_wav = wav_path + ".notrail.wav"
                run_ffmpeg([
                    "ffmpeg", "-y", "-i", wav_path,
                    "-t", f"{cut_at:.3f}",
                    "-af", f"afade=t=out:st={fade_st:.3f}:d=0.08",
                    "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
                    clean_wav
                ])
                os.replace(clean_wav, wav_path)
                return get_media_duration(wav_path)

    return total_dur


def read_local_history():
    if not os.path.exists(HISTORY_FILE):
        return {"used_ayahs": [], "used_video_ids": [], "wave": 1, "wave_done": []}
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {"used_ayahs": [], "used_video_ids": [], "wave": 1, "wave_done": []}
        return {
            "used_ayahs": data.get("used_ayahs", []) if isinstance(data.get("used_ayahs"), list) else [],
            "used_video_ids": data.get("used_video_ids", []) if isinstance(data.get("used_video_ids"), list) else [],
            "wave": data.get("wave", 1) if isinstance(data.get("wave"), int) and data.get("wave") >= 1 else 1,
            "wave_done": data.get("wave_done", []) if isinstance(data.get("wave_done"), list) else [],
        }
    except Exception:
        return {"used_ayahs": [], "used_video_ids": [], "wave": 1, "wave_done": []}


def load_history():
    if GITHUB_TOKEN and GITHUB_REPO:
        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{HISTORY_FILE}"
        headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
        try:
            r = requests.get(url, headers=headers, timeout=15)
            if r.status_code == 200:
                content = base64.b64decode(r.json()["content"]).decode("utf-8")
                raw = json.loads(content)
                data = {
                    "used_ayahs": raw.get("used_ayahs", []) if isinstance(raw.get("used_ayahs"), list) else [],
                    "used_video_ids": raw.get("used_video_ids", []) if isinstance(raw.get("used_video_ids"), list) else [],
                    "wave": raw.get("wave", 1) if isinstance(raw.get("wave"), int) and raw.get("wave") >= 1 else 1,
                    "wave_done": raw.get("wave_done", []) if isinstance(raw.get("wave_done"), list) else [],
                }
                tmp_dl = HISTORY_FILE + ".download.tmp"
                with open(tmp_dl, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp_dl, HISTORY_FILE)
                return data
            if r.status_code == 404:
                return read_local_history()
        except Exception as e:
            print(f"⚠️ تعذر جلب history.json من GitHub، سيتم استخدام النسخة المحلية: {e}")
    return read_local_history()


def save_history(history):
    """يحفظ السجل محلياً بطريقة ذرية ثم يزامنه مع GitHub دون إسقاط الفيديو عند أي تعثّر عابر."""
    clean_history = {
        "used_ayahs": history.get("used_ayahs", []),
        "used_video_ids": history.get("used_video_ids", []),
        "wave": history.get("wave", 1),
        "wave_done": history.get("wave_done", []),
    }
    temp_path = HISTORY_FILE + ".tmp"
    with open(temp_path, "w", encoding="utf-8") as f:
        json.dump(clean_history, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp_path, HISTORY_FILE)

    if GITHUB_TOKEN and GITHUB_REPO:
        url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{HISTORY_FILE}"
        headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
        encoded = base64.b64encode(json.dumps(clean_history, ensure_ascii=False, indent=2).encode("utf-8")).decode("utf-8")

        for _ in range(3):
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
        print("⚠️ تعذرت مزامنة history.json عبر API لحظياً؛ تم الحفظ محلياً وسيُرفع مع الدفعة.")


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
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
    metadata = json.loads(result.stdout)
    streams = metadata.get("streams", [])
    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    audio_streams = [s for s in streams if s.get("codec_type") == "audio"]
    if len(video_streams) != 1 or len(audio_streams) != 1:
        raise RuntimeError("الفيديو الناتج يجب أن يحتوي مسار صورة واحداً ومسار صوت واحداً بالضبط.")

    video = video_streams[0]
    audio = audio_streams[0]
    if (video.get("width"), video.get("height")) != (1080, 1920):
        raise RuntimeError(f"أبعاد الفيديو غير صحيحة: {video.get('width')}x{video.get('height')}.")

    format_duration = float(metadata.get("format", {}).get("duration", 0) or 0)
    video_duration = float(video.get("duration", format_duration) or format_duration)
    audio_duration = float(audio.get("duration", format_duration) or format_duration)
    tolerance = 0.12

    if format_duration < expected_duration - tolerance or video_duration < expected_duration - tolerance or audio_duration < expected_duration - tolerance:
        raise RuntimeError("مدة الفيديو الناتج أقصر من المتوقع.")


def prepare_clean_ayah_wav(mp3_path, wav_path):
    """يزيل الصمت الرقمي الميت فقط ويحافظ على همس الحروف الأخيرة مع تغيير البصمة الصوتية بنسبة 2.8%."""
    raw_dur = get_media_duration(mp3_path)
    speed_factor = 1.028
    trim_filter = (
        "silenceremove=start_periods=1:start_duration=0:start_threshold=-48dB:detection=peak,"
        "areverse,"
        "silenceremove=start_periods=1:start_duration=0:start_threshold=-58dB:detection=peak,"
        "areverse,"
        f"aresample=44100,asetrate=44100*{speed_factor},aresample=44100"
    )
    run_ffmpeg([
        "ffmpeg", "-y", "-i", mp3_path,
        "-map", "0:a:0", "-vn",
        "-af", trim_filter,
        "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
        wav_path
    ])
    dur = get_media_duration(wav_path)
    if dur < 0.4:
        run_ffmpeg([
            "ffmpeg", "-y", "-i", mp3_path,
            "-map", "0:a:0", "-vn",
            "-af", f"aresample=44100,asetrate=44100*{speed_factor},aresample=44100",
            "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le",
            wav_path
        ])
        dur = get_media_duration(wav_path)
    trailing_rest = max(0.0, (raw_dur / speed_factor) - dur)
    return dur, trailing_rest


def fetch_and_validate_mushaf_png(surah, ayah):
    """يجلب صورة المصحف ويتحقق أنها ضمن السقف البصري المناسب لشاشة الستوري."""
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


def get_arabic_font(size, bold=False):
    os.makedirs(WORK_DIR, exist_ok=True)
    font_name = "arabic_font_bold.ttf" if bold else "arabic_font.ttf"
    font_path = os.path.join(WORK_DIR, font_name)
    if not os.path.exists(font_path):
        font_urls = (
            [
                "https://raw.githubusercontent.com/google/fonts/main/ofl/tajawal/Tajawal-Bold.ttf",
                "https://raw.githubusercontent.com/google/fonts/main/ofl/tajawal/Tajawal-Medium.ttf",
            ]
            if bold else
            [
                "https://raw.githubusercontent.com/google/fonts/main/ofl/tajawal/Tajawal-Medium.ttf",
                "https://raw.githubusercontent.com/google/fonts/main/ofl/amiri/Amiri-Regular.ttf",
            ]
        )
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
    """يجلب «المختصر في تفسير القرآن الكريم» من مصدرين مع إعادة المحاولة."""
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
    return ""


def split_tafsir_chunks(tafsir_text, max_lines=2, wrap_width=34):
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
    """يرسم لوحة الآية مع بطاقة تفسير واضحة بلون ذهبي دافئ وخط كبير مريح للعين."""
    src = Image.open(raw_png_path).convert("RGBA")
    _, _, _, a0 = src.getpixel((0, 0))

    if a0 == 0:
        _, _, _, alpha = src.split()
    else:
        gray = src.convert("L")
        alpha = gray.point(lambda p: 0 if p >= 248 else min(255, int((255 - p) * 1.15)))

    canvas_w, canvas_h = 1080, 1920
    safe_top = 285
    safe_bottom = 1440
    max_content_h = safe_bottom - safe_top

    wrap_w = 34
    tafsir_lines = textwrap.wrap(tafsir_chunk, width=wrap_w) if tafsir_chunk else []
    tafsir_font_size = 44
    line_height = 64
    tafsir_pad_x = 44
    tafsir_pad_y = 22
    tafsir_gap = 42 if tafsir_lines else 0
    tafsir_box_h = (len(tafsir_lines) * line_height + tafsir_pad_y * 2) if tafsir_lines else 0
    tafsir_block_h = (tafsir_box_h + tafsir_gap) if tafsir_lines else 0

    target_w = 960
    ratio = target_w / src.width
    target_h = int(src.height * ratio)

    max_ayah_h = max(340, max_content_h - tafsir_block_h)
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
    tmp_draw = ImageDraw.Draw(canvas)

    tafsir_positions = []
    tafsir_box_rect = None
    t_font = get_arabic_font(tafsir_font_size, bold=True) if tafsir_lines else None
    if tafsir_lines:
        curr_y = start_y + target_h + tafsir_gap + tafsir_pad_y
        max_line_w = 0
        visual_tops = []
        visual_bottoms = []
        for line in tafsir_lines:
            kwargs = {"font": t_font, "direction": "rtl", "language": "ar"}
            bbox = tmp_draw.textbbox((0, 0), line, **kwargs)
            line_w = bbox[2] - bbox[0]
            max_line_w = max(max_line_w, line_w)
            lx = (canvas_w - line_w) // 2
            tafsir_positions.append((lx, curr_y, line))
            visual_tops.append(curr_y + bbox[1])
            visual_bottoms.append(curr_y + bbox[3])
            curr_y += line_height

        box_w = min(canvas_w - 96, max(420, max_line_w + tafsir_pad_x * 2))
        box_left = (canvas_w - box_w) // 2
        box_right = box_left + box_w
        actual_box_top = min(visual_tops) - tafsir_pad_y
        actual_box_bottom = max(visual_bottoms) + tafsir_pad_y
        tafsir_box_rect = [(box_left, actual_box_top), (box_right, actual_box_bottom)]

    scrim_layer = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    scrim_draw = ImageDraw.Draw(scrim_layer)
    scrim_top = 185
    content_bottom = tafsir_box_rect[1][1] if tafsir_box_rect else (start_y + total_block_h)
    scrim_bottom = min(1530, content_bottom + 75)
    scrim_draw.rounded_rectangle(
        [(36, scrim_top), (canvas_w - 36, scrim_bottom)],
        radius=70,
        fill=(0, 0, 0, 74)
    )
    scrim_blurred = scrim_layer.filter(ImageFilter.GaussianBlur(radius=45))
    canvas = Image.alpha_composite(canvas, scrim_blurred)

    if tafsir_box_rect:
        pill_layer = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        pill_draw = ImageDraw.Draw(pill_layer)
        pill_draw.rounded_rectangle(
            tafsir_box_rect,
            radius=32,
            fill=(10, 14, 20, 168),
            outline=(245, 208, 107, 55),
            width=2
        )
        canvas = Image.alpha_composite(canvas, pill_layer)

    text_shadow_layer = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    shadow_draw = ImageDraw.Draw(text_shadow_layer)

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

    for lx, ly, line in tafsir_positions:
        kwargs = {"font": t_font, "direction": "rtl", "language": "ar"}
        shadow_draw.text(
            (lx, ly + 2), line,
            fill=(0, 0, 0, 210),
            stroke_width=2,
            stroke_fill=(0, 0, 0, 210),
            **kwargs
        )

    blurred_text_shadow = text_shadow_layer.filter(ImageFilter.GaussianBlur(radius=3.5))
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
            fill=(245, 208, 107, 255),
            stroke_width=1,
            stroke_fill=(0, 0, 0, 175),
            **kwargs
        )

    overlay_path = os.path.join(WORK_DIR, overlay_name)
    canvas.save(overlay_path)
    return overlay_path


def probe_random_range(surah, start_ayah, max_ayah_in_surah, profile_key, used_set):
    """يبحث عن مقطع ذي قفلة مريحة ضمن 40–75 ثانية، ويمتد لحالة خاصة حتى 90 ثانية عند الحاجة."""
    if (profile_key, surah) in MISSING_PROFILE_SURAHS:
        return None

    is_short_surah = max_ayah_in_surah <= SHORT_SURAH_MAX_AYAHS
    if is_short_surah and start_ayah != 1:
        return None

    try:
        surah_meta = get_surah_uthmani_meta(surah)
    except Exception:
        return None

    os.makedirs(WORK_DIR, exist_ok=True)
    prof = RECITER_PROFILES[profile_key]
    selected = []
    total_audio_dur = 0.0
    last_is_comfortable = False

    for ayah in range(start_ayah, min(max_ayah_in_surah, start_ayah + 35) + 1):
        key = f"{profile_key}:{surah}:{ayah}"
        if key in used_set or (profile_key, surah, ayah) in KNOWN_WRONG_AYAH_FILES:
            break

        audio_url = f"{prof['url']}/{surah:03d}{ayah:03d}.mp3"
        stem = f"{profile_key}_{surah:03d}_{ayah:03d}"
        mp3_path = os.path.join(WORK_DIR, stem + ".mp3")
        wav_path = os.path.join(WORK_DIR, stem + ".wav")
        try:
            r = requests.get(audio_url, timeout=15)
            if r.status_code == 404 and ayah == start_ayah:
                MISSING_PROFILE_SURAHS.add((profile_key, surah))
                return None
            if r.status_code != 200 or len(r.content) < 512:
                break
            with open(mp3_path, "wb") as f:
                f.write(r.content)
            dur, trailing_rest = prepare_clean_ayah_wav(mp3_path, wav_path)

            basmala_split = 0.0
            basmala_img = None
            if ayah == 1:
                basmala_split = detect_basmala_split(surah, profile_key, wav_path=wav_path, total_dur=dur)
                if basmala_split > 0.0:
                    basmala_img = fetch_and_validate_mushaf_png(1, 1)
                    if not basmala_img:
                        basmala_split = 0.0

            raw_img = fetch_and_validate_mushaf_png(surah, ayah)
            if not raw_img:
                break
            tafsir_text = fetch_tafsir(surah, ayah)
            if not tafsir_text:
                break
        except Exception:
            break

        candidate_video = total_audio_dur + dur + prof["pad_sec"]
        if candidate_video > prof["max_sec"]:
            break

        word_count = surah_meta.get(ayah, {}).get("word_count", 1)
        effective_recitation_dur = max(0.5, dur - basmala_split)
        sec_per_word = effective_recitation_dur / word_count

        selected.append({
            "key": key,
            "ayah": ayah,
            "audio": wav_path,
            "raw_img": raw_img,
            "duration": dur,
            "basmala_split": basmala_split,
            "basmala_img": basmala_img,
            "tafsir_text": tafsir_text,
            "sec_per_word": sec_per_word,
            "trailing_rest": trailing_rest,
        })
        total_audio_dur += dur

        if is_short_surah:
            if ayah == max_ayah_in_surah:
                last_is_comfortable = True
                break
            continue

        is_comfortable, _, _ = evaluate_ending_comfort(
            surah, ayah, max_ayah_in_surah, surah_meta, selected, profile_key
        )
        last_is_comfortable = is_comfortable

        if ayah == max_ayah_in_surah and candidate_video >= 25.0:
            break

        if prof["min_sec"] <= candidate_video <= prof["target_max_sec"]:
            if is_comfortable:
                break

        elif candidate_video > prof["target_max_sec"]:
            if is_comfortable:
                break

    if not selected:
        return None

    final_dur = total_audio_dur + prof["pad_sec"]
    if final_dur > prof["max_sec"]:
        return None

    if is_short_surah:
        if start_ayah == 1 and selected[-1]["ayah"] == max_ayah_in_surah and 10.0 <= final_dur <= prof["max_sec"]:
            return selected
        return None

    min_allowed = 25.0 if selected[-1]["ayah"] == max_ayah_in_surah else prof["min_sec"]
    if final_dur >= min_allowed and last_is_comfortable:
        return selected

    return None


def attach_visuals(surah, surah_name, reciter_name, timed_items):
    """يجهّز لوحات المصحف والتفسير المتزامنة بدقة مع الصوت."""
    start_a = timed_items[0]["ayah"]
    end_a = timed_items[-1]["ayah"]
    ayah_label = f"الآية {start_a}" if start_a == end_a else f"الآيات ({start_a} - {end_a})"
    clean_surah_name = strip_arabic_diacritics(surah_name)
    doc_header = f"{clean_surah_name} | {ayah_label}  •  {reciter_name}"

    visual_segments = []
    for item in timed_items:
        ayah = item["ayah"]
        raw_img_path = item["raw_img"]
        basmala_split = item.get("basmala_split", 0.0)
        basmala_img = item.get("basmala_img")
        ayah_display_dur = max(0.5, item["duration"] - basmala_split)

        if basmala_split > 0.0 and basmala_img:
            ov_basmala = prepare_mushaf_overlay(
                basmala_img, f"overlay_basmala_s{surah}.png",
                tafsir_chunk="", doc_header=doc_header
            )
            visual_segments.append({"overlay": ov_basmala, "duration": basmala_split})

        tafsir_text = item.get("tafsir_text") or fetch_tafsir(surah, ayah)
        chunks = split_tafsir_chunks(tafsir_text, max_lines=2, wrap_width=34)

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
    if hit.get("duration", 0) < min_duration:
        return False
    tags_raw = (hit.get("tags") or "").lower()
    words = set(re.findall(r"[a-z]+", tags_raw))
    if not words.isdisjoint(EXCLUDED_BG_TAGS):
        return False
    return len(words & REQUIRED_NATURE_TAGS) >= 2


def fetch_nature_backgrounds(history, target_duration, allow_reset=True):
    """يسحب مشاهد طبيعة صافية من Pixabay مع معالجة خطأ 400 وإخفاء مفتاح API من السجلات."""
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
            if covered_dur >= needed_dur or len(selected_clips) >= 6:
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
                if covered_dur >= needed_dur or len(selected_clips) >= 6:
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
        history["used_video_ids"] = []
        save_history(history)
        return fetch_nature_backgrounds(history, target_duration, allow_reset=False)

    if not selected_clips or covered_dur + 0.05 < needed_dur:
        raise RuntimeError("لم تتوفر خلفيات طبيعية كافية من Pixabay.")

    BATCH_UPLOADERS.update(local_uploaders)
    return selected_clips


def render_video(surah_num, surah_name, timed_items, visual_segments, profile_key, history):
    prof = RECITER_PROFILES[profile_key]
    if not timed_items or not visual_segments:
        raise RuntimeError("بيانات التوقيت أو المقاطع المرئية فارغة.")

    start_ayah = timed_items[0]["ayah"]
    end_ayah = timed_items[-1]["ayah"]
    display_label = "تلاوة مجودة خاشعة" if "mujawwad" in profile_key else "تلاوة مرتلة خاشعة"

    timings = []
    t_cursor = 0.0
    for seg in visual_segments:
        timings.append((t_cursor, t_cursor + seg["duration"]))
        t_cursor += seg["duration"]

    pad_s = prof["pad_sec"]
    audio_timeline_dur = sum(float(item["duration"]) for item in timed_items)
    visual_timeline_dur = sum(float(seg["duration"]) for seg in visual_segments)
    if abs(audio_timeline_dur - visual_timeline_dur) > 0.08:
        raise RuntimeError("عدم تطابق توقيت الصوت والصورة.")

    total_video_dur = t_cursor + pad_s
    if total_video_dur > prof["max_sec"] + 0.001:
        raise RuntimeError(f"مدة المقطع {total_video_dur:.2f}s تتجاوز السقف {prof['max_sec']:.2f}s.")

    fade_start = max(0.0, total_video_dur - 1.0)
    afade_start = max(0.0, total_video_dur - 0.85)

    bg_clips = fetch_nature_backgrounds(history, total_video_dur)
    num_bg = len(bg_clips)
    num_segs = len(visual_segments)
    num_ayahs = len(timed_items)

    base_stem = f"{profile_key}_s{surah_num}_a{start_ayah}_{end_ayah}"
    output_filename = f"{base_stem}.mp4"
    audio_filename = f"{base_stem}.mp3"
    output_path = os.path.join(OUTPUT_DIR, output_filename)
    audio_output_path = os.path.join(OUTPUT_DIR, audio_filename)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    os.makedirs(WORK_DIR, exist_ok=True)
    render_path = os.path.join(WORK_DIR, f"rendering_{output_filename}")
    compressed_path = os.path.join(WORK_DIR, f"compressed_{output_filename}")
    render_mp3_path = os.path.join(WORK_DIR, f"rendering_{audio_filename}")

    cmd = ["ffmpeg", "-y"]
    for clip in bg_clips:
        cmd.extend(["-i", clip["path"]])
    for seg in visual_segments:
        cmd.extend(["-i", seg["overlay"]])
    for item in timed_items:
        cmd.extend(["-i", item["audio"]])

    filter_parts = []
    for i in range(num_bg):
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
        concat_tokens = [f"[{audio_start_idx + i}:a]" for i in range(num_ayahs)]
        filter_parts.append(f"{''.join(concat_tokens)}concat=n={num_ayahs}:v=0:a=1[raw_a]")

    # كسر البصمة الصوتية مع الحفاظ على المدة والتزامن 100% دون المساس بسقف الآيات
    filter_parts.append(
        f"[raw_a]aresample=44100,asetrate=44100*1.015,atempo=0.98522167,aresample=44100,"
        f"highpass=f=65,lowpass=f=14500,"
        f"equalizer=f=320:t=q:w=1.2:g=1.4,equalizer=f=2400:t=q:w=1.5:g=-1.6,equalizer=f=5200:t=q:w=1.4:g=1.2,"
        f"adelay=0|7,{prof['echo']},apad=pad_dur={pad_s:.2f}[voice_pad]"
    )
    filter_parts.append(
        f"anoisesrc=d={total_video_dur:.3f}:c=brown:r=44100:a=0.003,"
        f"lowpass=f=420,highpass=f=45[amb_a]"
    )
    filter_parts.append(
        f"[voice_pad][amb_a]amix=inputs=2:duration=first:dropout_transition=0,"
        f"loudnorm=I=-14:TP=-1.5:LRA=11,"
        f"afade=t=out:st={afade_start:.3f}:d=0.85[aout]"
    )

    cmd.extend([
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vout]",
        "-map", "[aout]",
        "-map_metadata", "-1",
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

    run_ffmpeg([
        "ffmpeg", "-y", "-i", render_path,
        "-map_metadata", "-1",
        "-vn", "-c:a", "libmp3lame", "-b:a", "192k",
        render_mp3_path
    ])

    max_bytes = 48 * 1024 * 1024
    if os.path.getsize(render_path) > max_bytes:
        target_v_kbps = max(1200, int((44 * 1024 * 8) / total_video_dur) - 192)
        run_ffmpeg([
            "ffmpeg", "-y", "-i", render_path,
            "-map_metadata", "-1",
            "-c:v", "libx264", "-b:v", f"{target_v_kbps}k",
            "-maxrate", f"{target_v_kbps}k", "-bufsize", f"{target_v_kbps * 2}k",
            "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-c:a", "copy", compressed_path
        ])
        validate_rendered_video(compressed_path, total_video_dur)
        os.replace(compressed_path, render_path)

    shutil.move(render_path, output_path)
    shutil.move(render_mp3_path, audio_output_path)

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
        "id": base_stem,
        "file_path": output_path,
        "audio_path": audio_output_path,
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


def build_random_clip_for_reciter(surahs_list, history, target_reciter, allow_reset=True):
    """يختار مقطعاً بمرونة بين المقاطع المشهورة وكامل المصحف بمدة 40–75ث (وحتى 90ث للقفلة المريحة)."""
    used_set = set(history["used_ayahs"])
    reciter_profiles = [
        k for k, v in RECITER_PROFILES.items()
        if v["reciter_id"] == target_reciter and is_profile_online(k)
    ]
    if not reciter_profiles:
        raise RuntimeError(f"مصدر الصوت غير متاح حالياً للقارئ: {target_reciter}")

    surahs_by_num = {s["number"]: s for s in surahs_list}
    sig_surahs = RECITER_SIGNATURE_SURAHS.get(target_reciter, set())

    candidates = []

    famous_shuffled = list(FAMOUS_PASSAGES)
    random.shuffle(famous_shuffled)
    for s_num, s_ayah, _ in famous_shuffled[:6]:
        if s_num in surahs_by_num:
            candidates.append((surahs_by_num[s_num], [s_ayah]))

    all_surahs = list(surahs_list)
    random.shuffle(all_surahs)
    all_surahs.sort(key=lambda s: 0 if (s["number"] in sig_surahs and random.random() < 0.45) else 1)

    for s_info in all_surahs:
        max_ayahs = s_info["numberOfAyahs"]
        if max_ayahs <= SHORT_SURAH_MAX_AYAHS:
            candidates.append((s_info, [1]))
        else:
            starts = list(range(1, max_ayahs + 1))
            random.shuffle(starts)
            candidates.append((s_info, starts[:4]))

    attempts = 0
    for s_info, start_list in candidates:
        surah_num = s_info["number"]
        max_ayahs = s_info["numberOfAyahs"]
        random.shuffle(reciter_profiles)

        for profile_key in reciter_profiles:
            if (profile_key, surah_num) in MISSING_PROFILE_SURAHS:
                continue

            for start_ayah in start_list:
                if f"{profile_key}:{surah_num}:{start_ayah}" in used_set:
                    continue
                attempts += 1
                if attempts > 55:
                    break

                if os.path.exists(WORK_DIR):
                    shutil.rmtree(WORK_DIR)
                os.makedirs(WORK_DIR, exist_ok=True)

                timed = probe_random_range(surah_num, start_ayah, max_ayahs, profile_key, used_set)
                if timed:
                    timed[-1]["duration"] = trim_trailing_breath(timed[-1]["audio"])
                    surah_name = s_info["name"]
                    reciter_name = RECITER_PROFILES[profile_key]["reciter_name"]
                    visuals = attach_visuals(surah_num, surah_name, reciter_name, timed)
                    return render_video(surah_num, surah_name, timed, visuals, profile_key, history)

            if attempts > 55:
                break
        if attempts > 55:
            break

    if allow_reset:
        print(f"🔄 اكتملت دورة آيات القارئ ({target_reciter})؛ جاري تسجيل الإتمام وتجديد السجل...")
        wave_done = history.setdefault("wave_done", [])
        if target_reciter not in wave_done:
            wave_done.append(target_reciter)
        reciter_prefixes = tuple(
            f"{k}:" for k, v in RECITER_PROFILES.items() if v["reciter_id"] == target_reciter
        )
        history["used_ayahs"] = [
            x for x in history["used_ayahs"] if not x.startswith(reciter_prefixes)
        ]
        save_history(history)
        return build_random_clip_for_reciter(surahs_list, history, target_reciter, allow_reset=False)

    raise RuntimeError(f"تعذر تجهيز مقطع جديد بوقف مريح للقارئ: {target_reciter}")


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
        os.replace(temp_path, BATCH_FILE)
    finally:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass


def load_existing_batch_by_reciter():
    """يقرأ عينات الأمس لحماية موقع أي قارئ تعثّر توليد مقطعه اليوم."""
    existing = {}
    if os.path.exists(BATCH_FILE):
        try:
            with open(BATCH_FILE, "r", encoding="utf-8") as f:
                old_items = json.load(f)
            if isinstance(old_items, list):
                for item in old_items:
                    rec_id = item.get("reciter_id")
                    fp = item.get("file_path", "")
                    if rec_id and fp and os.path.exists(fp):
                        existing[rec_id] = item
        except Exception:
            pass
    return existing


def cleanup_old_videos(active_file_paths):
    """يُبقي فقط ملفات اليوم (الفيديوهات + الصوتيات) في المستودع ويحذف أي ملفات قديمة."""
    active_abs = {os.path.abspath(p) for p in active_file_paths if p}
    for root, dirs, files in os.walk(OUTPUT_DIR, topdown=False):
        for fname in files:
            fp = os.path.join(root, fname)
            if os.path.abspath(fp) not in active_abs:
                try:
                    os.remove(fp)
                except OSError:
                    pass
        if os.path.abspath(root) != os.path.abspath(OUTPUT_DIR):
            try:
                os.rmdir(root)
            except OSError:
                pass


def run_daily_batch():
    if not features.check("raqm"):
        raise RuntimeError("دعم تشكيل العربية (libraqm) غير متوفر في Pillow؛ تم الإيقاف لمنع تقطع نص التفسير.")

    surah_response = requests.get("https://api.alquran.cloud/v1/surah", timeout=15)
    surah_response.raise_for_status()
    surah_payload = surah_response.json()
    if surah_payload.get("code") != 200 or not isinstance(surah_payload.get("data"), list):
        raise RuntimeError("تعذر الحصول على بيانات السور.")
    surahs_list = surah_payload["data"]

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    history = load_history()
    BATCH_UPLOADERS.clear()
    MISSING_PROFILE_SURAHS.clear()
    SURAH_META_CACHE.clear()

    current_wave = history.get("wave", 1)
    wave_slots = RECITER_WAVES[(current_wave - 1) % len(RECITER_WAVES)]
    slots = wave_slots[:DAILY_LIMIT]
    batch_by_reciter = load_existing_batch_by_reciter()
    succeeded_count = 0

    for idx, reciter_id in enumerate(slots, start=1):
        print(f"⏳ [الموجة {current_wave} | {idx}/{DAILY_LIMIT}] جاري اختيار وتجهيز تلاوة مريحة القفلة للقارئ: {reciter_id}...")
        try:
            clip_info = build_random_clip_for_reciter(surahs_list, history, reciter_id)
            batch_by_reciter[reciter_id] = clip_info
            succeeded_count += 1
            ordered_batch = [batch_by_reciter[r] for r in slots if r in batch_by_reciter]
            save_batch_atomic(ordered_batch)
            print(f"✅ [{idx}/{DAILY_LIMIT}] {clip_info['reciter_short']} -> {clip_info['file_path']} + {clip_info['audio_path']} ({clip_info['duration']}s)")
        except Exception as e:
            print(f"❌ تعثّر مقطع {reciter_id} اليوم (تم الإبقاء على عينته السابقة): {e}")
            continue

    if succeeded_count == 0:
        raise RuntimeError("فشل توليد جميع المقاطع اليوم؛ تم الإبقاء على فيديوهات الأمس دون حذف.")

    final_batch = [batch_by_reciter[r] for r in slots if r in batch_by_reciter]
    save_batch_atomic(final_batch)

    keep_files = []
    for x in final_batch:
        keep_files.append(x["file_path"])
        if x.get("audio_path"):
            keep_files.append(x["audio_path"])
    cleanup_old_videos(keep_files)

    wave_done = history.get("wave_done", [])
    if all(r in wave_done for r in slots):
        next_wave = current_wave + 1
        history["wave"] = next_wave
        history["wave_done"] = []
        save_history(history)
        print(f"🌟 أتمّ جميع قراء الموجة {current_wave} ختماتهم؛ سيتم الانتقال تلقائياً إلى الموجة {next_wave} غداً!")

    if os.path.exists(WORK_DIR):
        shutil.rmtree(WORK_DIR)

    print(f"🎉 اكتملت الدفعة اليومية بنجاح ({succeeded_count}/{DAILY_LIMIT} عينات جديدة، الإجمالي في المستودع: {len(final_batch)})!")


if __name__ == "__main__":
    run_daily_batch()
