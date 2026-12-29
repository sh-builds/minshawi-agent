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
INTER_AYAH_GAP = 0.15     # فاصل تنفس طبيعي موحّد بين الآيات بعد إزالة الصمت الرقمي الميت
MAX_STORY_SEC = 58.0      # سقف صارم يناسب ستوري واحد كامل (أقل من 60 ثانية)
MAX_MUSHAF_ASPECT = 0.72  # الحد الأقصى لنسبة ارتفاع صورة الآية إلى عرضها (لمنع الآيات العملاقة)

WATERMARK_TEXT = ""
WORK_DIR = "temp_build"
OUTPUT_DIR = "daily_videos"
HISTORY_FILE = "history.json"
BATCH_FILE = "pending_batch.json"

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

# مرتبة حسب أوقات الذروة اليومية (الصباح، الظهر، المساء، ذروة الليل، آخر الليل)
DAILY_SLOTS = ["husary", "abdulbasit", "qatami", "minshawi", "dosari"]

# 130 مقطعاً منتقىً بعناية تبدأ وتنتهي عند تمام المعنى وبمدة تناسب الستوري الواحد (< 58 ثانية)
CURATED_GEMS = [
    # --- 1. الشيخ محمد صديق المنشاوي (26 مقطعاً) ---
    (93, 1, 11,  "minshawi_mujawwad", "مقام النهاوند - سورة الضحى كاملة"),
    (94, 1, 8,   "minshawi_mujawwad", "مقام النهاوند - سورة الشرح كاملة"),
    (95, 1, 8,   "minshawi_mujawwad", "مقام النهاوند - سورة التين كاملة"),
    (97, 1, 5,   "minshawi_mujawwad", "مقام النهاوند - سورة القدر كاملة"),
    (103, 1, 3,  "minshawi_mujawwad", "مقام النهاوند - سورة العصر كاملة"),
    (112, 1, 4,  "minshawi_mujawwad", "مقام النهاوند - سورة الإخلاص كاملة"),
    (31, 12, 13, "minshawi_mujawwad", "مقام النهاوند - وصايا لقمان"),
    (31, 16, 17, "minshawi_mujawwad", "مقام النهاوند - يا بني إنها إن تك مثقال حبة"),
    (12, 83, 86, "minshawi_murattal", "مقام النهاوند - إنما أشكو بثي وحزني إلى الله"),
    (12, 98, 101,"minshawi_murattal", "تلاوة مرتلة خاشعة - رب قد آتيتني من الملك"),
    (59, 22, 24, "minshawi_mujawwad", "مقام النهاوند - هو الله الذي لا إله إلا هو"),
    (40, 44, 44, "minshawi_mujawwad", "مقام النهاوند - وأفوض أمري إلى الله"),
    (89, 27, 30, "minshawi_mujawwad", "مقام النهاوند - يا أيتها النفس المطمئنة"),
    (21, 83, 84, "minshawi_mujawwad", "مقام الحجاز - دعاء أيوب عليه السلام"),
    (21, 87, 88, "minshawi_mujawwad", "مقام الصبا - دعاء يونس عليه السلام"),
    (21, 89, 90, "minshawi_mujawwad", "مقام النهاوند - دعاء زكريا عليه السلام"),
    (39, 53, 53, "minshawi_mujawwad", "مقام الحجاز - قل يا عبادي الذين أسرفوا"),
    (25, 63, 67, "minshawi_murattal", "تلاوة مرتلة خاشعة - وعباد الرحمن"),
    (25, 72, 77, "minshawi_murattal", "تلاوة مرتلة خاشعة - أولئك يجزون الغرفة"),
    (50, 16, 19, "minshawi_murattal", "تلاوة مرتلة خاشعة - ونحن أقرب إليه من حبل الوريد"),
    (16, 96, 97, "minshawi_mujawwad", "مقام النهاوند - من عمل صالحا من ذكر أو أنثى"),
    (3, 8, 9,    "minshawi_mujawwad", "مقام النهاوند - ربنا لا تزغ قلوبنا"),
    (14, 40, 41, "minshawi_mujawwad", "مقام النهاوند - رب اجعلني مقيم الصلاة"),
    (28, 24, 25, "minshawi_mujawwad", "مقام الصبا - رب إني لما أنزلت إلي من خير فقير"),
    (65, 2, 3,   "minshawi_mujawwad", "مقام النهاوند - ومن يتق الله يجعل له مخرجا"),
    (33, 56, 56, "minshawi_mujawwad", "مقام النهاوند - إن الله وملائكته يصلون على النبي"),

    # --- 2. الشيخ عبد الباسط عبد الصمد (26 مقطعاً) ---
    (93, 1, 7,   "abdulbasit_mujawwad", "تلاوة مجودة خاشعة - مطلع سورة الضحى"),
    (94, 1, 8,   "abdulbasit_mujawwad", "تلاوة مجودة خاشعة - سورة الشرح كاملة"),
    (95, 1, 8,   "abdulbasit_mujawwad", "تلاوة مجودة خاشعة - سورة التين كاملة"),
    (82, 1, 6,   "abdulbasit_mujawwad", "تلاوة مجودة - مطلع سورة الانفطار"),
    (97, 1, 5,   "abdulbasit_mujawwad", "تلاوة مجودة - سورة القدر كاملة"),
    (99, 1, 8,   "abdulbasit_mujawwad", "تلاوة مجودة - سورة الزلزلة كاملة"),
    (103, 1, 3,  "abdulbasit_mujawwad", "تلاوة مجودة - سورة العصر كاملة"),
    (49, 13, 13, "abdulbasit_mujawwad", "تلاوة مجودة - يا أيها الناس إنا خلقناكم"),
    (55, 1, 13,  "abdulbasit_murattal", "تلاوة مرتلة - مطلع سورة الرحمن"),
    (55, 26, 30, "abdulbasit_mujawwad", "تلاوة مجودة - كل من عليها فان"),
    (89, 27, 30, "abdulbasit_mujawwad", "تلاوة مجودة - يا أيتها النفس المطمئنة"),
    (24, 35, 35, "abdulbasit_mujawwad", "تلاوة مجودة - الله نور السماوات والأرض"),
    (59, 22, 24, "abdulbasit_mujawwad", "تلاوة مجودة - هو الله الذي لا إله إلا هو"),
    (2, 152, 157,"abdulbasit_murattal", "تلاوة مرتلة - فاذكروني أذكركم"),
    (2, 285, 286,"abdulbasit_murattal", "تلاوة مرتلة - آمن الرسول"),
    (3, 26, 27,  "abdulbasit_mujawwad", "تلاوة مجودة - قل اللهم مالك الملك"),
    (3, 133, 136,"abdulbasit_murattal", "تلاوة مرتلة - وسارعوا إلى مغفرة من ربكم"),
    (13, 28, 29, "abdulbasit_mujawwad", "تلاوة مجودة - ألا بذكر الله تطمئن القلوب"),
    (15, 45, 50, "abdulbasit_murattal", "تلاوة مرتلة - إن المتقين في جنات وعيون"),
    (18, 107, 110,"abdulbasit_murattal","تلاوة مرتلة - خواتيم سورة الكهف"),
    (23, 1, 11,  "abdulbasit_murattal", "تلاوة مرتلة - قد أفلح المؤمنون"),
    (26, 78, 85, "abdulbasit_murattal", "تلاوة مرتلة - الذي خلقني فهو يهدين"),
    (36, 55, 58, "abdulbasit_mujawwad", "تلاوة مجودة - سلام قولا من رب رحيم"),
    (39, 73, 75, "abdulbasit_murattal", "تلاوة مرتلة - وسيق الذين اتقوا ربهم إلى الجنة"),
    (50, 31, 35, "abdulbasit_murattal", "تلاوة مرتلة - وأزلفت الجنة للمتقين"),
    (76, 5, 12,  "abdulbasit_murattal", "تلاوة مرتلة - إن الأبرار يشربون من كأس"),

    # --- 3. الشيخ محمود خليل الحصري (26 مقطعاً) ---
    (1, 1, 7,    "husary_murattal", "تلاوة محققة خاشعة - سورة الفاتحة كاملة"),
    (2, 285, 286, "husary_murattal", "تلاوة محققة خاشعة - آمن الرسول"),
    (3, 190, 194, "husary_murattal", "تلاوة محققة خاشعة - إن في خلق السماوات والأرض"),
    (17, 23, 25,  "husary_mujawwad", "تلاوة مجودة - وقضى ربك ألا تعبدوا إلا إياه"),
    (23, 1, 11,   "husary_murattal", "تلاوة محققة - قد أفلح المؤمنون"),
    (33, 41, 44,  "husary_mujawwad", "تلاوة مجودة - يا أيها الذين آمنوا اذكروا الله"),
    (59, 21, 24,  "husary_murattal", "تلاوة محققة - لو أنزلنا هذا القرآن على جبل"),
    (67, 1, 5,    "husary_murattal", "تلاوة محققة - تبارك الذي بيده الملك"),
    (87, 1, 15,   "husary_murattal", "تلاوة محققة - مطلع سورة الأعلى"),
    (94, 1, 8,    "husary_murattal", "تلاوة محققة - سورة الشرح كاملة"),
    (95, 1, 8,    "husary_murattal", "تلاوة محققة - سورة التين كاملة"),
    (103, 1, 3,   "husary_mujawwad", "تلاوة مجودة - سورة العصر كاملة"),
    (112, 1, 4,   "husary_mujawwad", "تلاوة مجودة - سورة الإخلاص كاملة"),
    (2, 186, 186, "husary_mujawwad", "تلاوة مجودة - وإذا سألك عبادي عني فإني قريب"),
    (2, 255, 255, "husary_murattal", "تلاوة محققة - آية الكرسي"),
    (3, 146, 148, "husary_murattal", "تلاوة محققة - فآتاهم الله ثواب الدنيا"),
    (7, 54, 56,   "husary_murattal", "تلاوة محققة - إن ربكم الله الذي خلق السماوات"),
    (8, 2, 4,     "husary_murattal", "تلاوة محققة - إنما المؤمنون الذين إذا ذكر الله"),
    (10, 9, 10,   "husary_mujawwad", "تلاوة مجودة - دعواهم فيها سبحانك اللهم"),
    (13, 20, 24,  "husary_murattal", "تلاوة محققة - سلام عليكم بما صبرتم"),
    (16, 125, 128,"husary_murattal", "تلاوة محققة - ادع إلى سبيل ربك بالحكمة"),
    (24, 36, 38,  "husary_murattal", "تلاوة محققة - في بيوت أذن الله أن ترفع"),
    (29, 64, 69,  "husary_murattal", "تلاوة محققة - والذين جاهدوا فينا لنهدينهم سبلنا"),
    (35, 33, 35,  "husary_murattal", "تلاوة محققة - الحمد لله الذي أذهب عنا الحزن"),
    (42, 36, 39,  "husary_murattal", "تلاوة محققة - فما أوتيتم من شيء فمتاع الحياة الدنيا"),
    (61, 10, 13,  "husary_murattal", "تلاوة محققة - هل أدلكم على تجارة تنجيكم"),

    # --- 4. الشيخ ياسر الدوسري (26 مقطعاً) ---
    (3, 26, 27,   "dosari", "تلاوة محرابية خاشعة - قل اللهم مالك الملك"),
    (14, 37, 41,  "dosari", "تلاوة خاشعة - دعاء إبراهيم عليه السلام"),
    (19, 1, 6,    "dosari", "تلاوة خاشعة - مطلع سورة مريم"),
    (20, 1, 8,    "dosari", "تلاوة خاشعة - مطلع سورة طه"),
    (23, 115, 118,"dosari", "تلاوة خاشعة - أفحسبتم أنما خلقناكم عبثا"),
    (39, 73, 75,  "dosari", "تلاوة خاشعة - وسيق الذين اتقوا ربهم إلى الجنة"),
    (50, 19, 22,  "dosari", "تلاوة خاشعة - وجاءت سكرة الموت بالحق"),
    (67, 1, 5,    "dosari", "تلاوة خاشعة - مطلع سورة الملك"),
    (99, 1, 8,    "dosari", "تلاوة خاشعة - سورة الزلزلة كاملة"),
    (112, 1, 4,   "dosari", "تلاوة خاشعة - سورة الإخلاص كاملة"),
    (113, 1, 5,   "dosari", "تلاوة خاشعة - سورة الفلق كاملة"),
    (114, 1, 6,   "dosari", "تلاوة خاشعة - سورة الناس كاملة"),
    (2, 285, 286, "dosari", "تلاوة خاشعة - آمن الرسول"),
    (3, 173, 175, "dosari", "تلاوة خاشعة - حسبنا الله ونعم الوكيل"),
    (9, 51, 52,   "dosari", "تلاوة خاشعة - قل لن يصيبنا إلا ما كتب الله لنا"),
    (11, 41, 44,  "dosari", "تلاوة خاشعة - وقيل يا أرض ابلعي ماءك"),
    (12, 83, 86,  "dosari", "تلاوة خاشعة - إنما أشكو بثي وحزني إلى الله"),
    (17, 78, 82,  "dosari", "تلاوة خاشعة - أقم الصلاة لدلوك الشمس"),
    (20, 25, 35,  "dosari", "تلاوة خاشعة - رب اشرح لي صدري"),
    (21, 87, 90,  "dosari", "تلاوة خاشعة - لا إله إلا أنت سبحانك"),
    (27, 59, 62,  "dosari", "تلاوة خاشعة - أمن يجيب المضطر إذا دعاه"),
    (32, 15, 17,  "dosari", "تلاوة خاشعة - تتجافى جنوبهم عن المضاجع"),
    (39, 53, 55,  "dosari", "تلاوة خاشعة - قل يا عبادي الذين أسرفوا"),
    (52, 17, 21,  "dosari", "تلاوة خاشعة - إن المتقين في جنات ونعيم"),
    (75, 20, 30,  "dosari", "تلاوة خاشعة - كلا بل تحبون العاجلة"),
    (89, 27, 30,  "dosari", "تلاوة خاشعة - يا أيتها النفس المطمئنة"),

    # --- 5. الشيخ ناصر القطامي (26 مقطعاً) ---
    (109, 1, 6,   "qatami", "تلاوة نجدية خاشعة - سورة الكافرون كاملة"),
    (91, 1, 10,   "qatami", "تلاوة خاشعة - مطلع سورة الشمس"),
    (93, 1, 11,   "qatami", "تلاوة خاشعة - سورة الضحى كاملة"),
    (94, 1, 8,    "qatami", "تلاوة خاشعة - سورة الشرح كاملة"),
    (95, 1, 8,    "qatami", "تلاوة خاشعة - سورة التين كاملة"),
    (99, 1, 8,    "qatami", "تلاوة خاشعة - سورة الزلزلة كاملة"),
    (6, 59, 61,   "qatami", "تلاوة خاشعة - وعنده مفاتح الغيب"),
    (10, 61, 64,  "qatami", "تلاوة خاشعة - ألا إن أولياء الله لا خوف عليهم"),
    (18, 107, 110,"qatami", "تلاوة خاشعة - خواتيم سورة الكهف"),
    (27, 60, 62,  "qatami", "تلاوة خاشعة - أمن يجيب المضطر إذا دعاه"),
    (35, 29, 32,  "qatami", "تلاوة خاشعة - إن الذين يتلون كتاب الله"),
    (41, 30, 32,  "qatami", "تلاوة خاشعة - إن الذين قالوا ربنا الله ثم استقاموا"),
    (56, 88, 96,  "qatami", "تلاوة خاشعة - خواتيم سورة الواقعة"),
    (78, 31, 40,  "qatami", "تلاوة خاشعة - إن للمتقين مفازا"),
    (3, 190, 194, "qatami", "تلاوة خاشعة - إن في خلق السماوات والأرض"),
    (7, 23, 26,   "qatami", "تلاوة خاشعة - ربنا ظلمنا أنفسنا"),
    (10, 107, 109,"qatami", "تلاوة خاشعة - وإن يمسسك الله بضر فلا كاشف له إلا هو"),
    (14, 24, 27,  "qatami", "تلاوة خاشعة - ألم تر كيف ضرب الله مثلا كلمة طيبة"),
    (18, 10, 12,  "qatami", "تلاوة خاشعة - إذ أوى الفتية إلى الكهف"),
    (25, 63, 67,  "qatami", "تلاوة خاشعة - وعباد الرحمن"),
    (28, 83, 85,  "qatami", "تلاوة خاشعة - تلك الدار الآخرة"),
    (30, 17, 21,  "qatami", "تلاوة خاشعة - فسبحان الله حين تمسون وحين تصبحون"),
    (36, 78, 83,  "qatami", "تلاوة خاشعة - أوليس الذي خلق السماوات والأرض"),
    (40, 7, 9,    "qatami", "تلاوة خاشعة - الذين يحملون العرش ومن حوله"),
    (46, 13, 16,  "qatami", "تلاوة خاشعة - إن الذين قالوا ربنا الله ثم استقاموا"),
    (67, 23, 30,  "qatami", "تلاوة خاشعة - قل هو الذي أنشأكم"),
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


def normalize_history(data):
    """يتحقق من بنية سجل الاستخدام دون إسقاط أي عناصر موجودة."""
    if not isinstance(data, dict):
        raise RuntimeError("ملف history.json غير صالح: الجذر يجب أن يكون كائناً JSON.")

    normalized = {}
    for key in ("used_ayahs", "used_video_ids"):
        value = data.get(key, [])
        if not isinstance(value, list):
            raise RuntimeError(f"ملف history.json غير صالح: {key} يجب أن تكون قائمة.")
        normalized[key] = value
    return normalized


def read_local_history():
    if not os.path.exists(HISTORY_FILE):
        return {"used_ayahs": [], "used_video_ids": []}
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
                with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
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


def probe_exact_range(surah, start_ayah, end_ayah, profile_key, used_set):
    if start_ayah < 1:
        return None
    os.makedirs(WORK_DIR, exist_ok=True)
    prof = RECITER_PROFILES[profile_key]
    base_audio_url = prof["url"]
    selected = []
    total_audio_dur = 0.0

    for ayah in range(start_ayah, end_ayah + 1):
        key = f"{profile_key}:{surah}:{ayah}"
        if key in used_set:
            return None

        basmala_split = 0.0
        basmala_img = None
        if ayah == 1:
            basmala_split = detect_basmala_split(surah, profile_key)
            if basmala_split is None:
                return None
            if basmala_split > 0.0:
                basmala_img = fetch_and_validate_mushaf_png(1, 1)
                if not basmala_img:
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
            dur = prepare_clean_ayah_wav(mp3_path, wav_path)
            if basmala_split > 0.0 and (dur - basmala_split) < 0.8:
                return None
            raw_img = fetch_and_validate_mushaf_png(surah, ayah)
            if not raw_img:
                return None
        except Exception:
            return None

        selected.append({
            "key": key,
            "ayah": ayah,
            "audio": wav_path,
            "raw_img": raw_img,
            "duration": dur,
            "basmala_split": basmala_split,
            "basmala_img": basmala_img
        })
        total_audio_dur += dur

    gaps_dur = max(0, len(selected) - 1) * INTER_AYAH_GAP
    final_dur = total_audio_dur + gaps_dur + prof["pad_sec"]
    if selected and prof["min_sec"] <= final_dur <= prof["max_sec"]:
        return selected
    return None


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

    if not selected_clips:
        raise RuntimeError("لم يتم العثور على خلفيات طبيعية مناسبة في Pixabay.")

    # لا نعيد خلفية غير كافية ثم نعتمد على تجميد آخر إطار لإكمال الفيديو.
    if covered_dur + 0.05 < needed_dur:
        raise RuntimeError(
            f"مدة الخلفيات غير كافية: المتاح {covered_dur:.2f}s والمطلوب {needed_dur:.2f}s؛ أُلغي الإنتاج حفاظاً على اكتمال الفيديو."
        )

    BATCH_UPLOADERS.update(local_uploaders)
    return selected_clips


def render_video(surah_num, surah_name, timed_items, visual_segments, profile_key, history, label=""):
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
    if total_video_dur > prof["max_sec"] + 0.001:
        raise RuntimeError(
            f"مدة المقطع {total_video_dur:.2f}s تتجاوز السقف {prof['max_sec']:.2f}s؛ لن يتم قص التلاوة تلقائياً."
        )
    fade_start = max(0.0, total_video_dur - 1.0)
    afade_start = max(0.0, total_video_dur - 0.85)

    bg_clips = fetch_nature_backgrounds(history, total_video_dur)
    num_bg = len(bg_clips)
    num_segs = len(visual_segments)
    num_ayahs = len(timed_items)

    output_filename = f"{profile_key}_s{surah_num}_a{start_ayah}_{end_ayah}.mp4"
    output_path = os.path.join(OUTPUT_DIR, output_filename)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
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
        filter_parts.append(f"[{audio_start_idx}:a]acopy[raw_a]")
    else:
        concat_tokens = []
        for i in range(num_ayahs):
            concat_tokens.append(f"[{audio_start_idx + i}:a]")
            if i < num_ayahs - 1:
                filter_parts.append(f"anullsrc=r=44100:cl=stereo:d={INTER_AYAH_GAP:.2f}[gap_{i}]")
                concat_tokens.append(f"[gap_{i}]")
        total_audio_segments = 2 * num_ayahs - 1
        filter_parts.append(
            f"{''.join(concat_tokens)}concat=n={total_audio_segments}:v=0:a=1[raw_a]"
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


def select_and_build_clip(surahs_map, history, target_reciter, allow_reset=True):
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
        and g[1] >= 1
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
            visuals = attach_visuals(surah_num, surah_name, reciter_name, timed)
            return render_video(
                surah_num, surah_name,
                timed, visuals, profile_key, history, label=label
            )

    if allow_reset and history["used_ayahs"]:
        print("🔄 اكتملت دورة المقاطع المختارة! جاري تجديد السجل تلقائياً...")
        history["used_ayahs"] = []
        save_history(history)
        return select_and_build_clip(surahs_map, history, target_reciter, allow_reset=False)

    raise RuntimeError(f"تعذر توليد مقطع جديد للقارئ: {target_reciter}")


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


def load_existing_batch_by_reciter():
    """يقرأ الدفعة السابقة لحماية فيديوهات القراء الآخرين إذا تعثّر أحد القراء اليوم."""
    existing = {}
    if os.path.exists(BATCH_FILE):
        try:
            with open(BATCH_FILE, "r", encoding="utf-8") as f:
                old_items = json.load(f)
            for item in old_items:
                rec_id = item.get("reciter_id")
                fp = item.get("file_path", "")
                if rec_id and fp and os.path.exists(fp):
                    existing[rec_id] = item
        except Exception:
            pass
    return existing


def validate_curated_gems(surahs_map):
    """يتحقق من أرقام السور وحدود الآيات قبل بدء أي عملية إنتاج."""
    seen = set()
    errors = []
    unverified_basmala = []

    for index, gem in enumerate(CURATED_GEMS, start=1):
        if not isinstance(gem, (tuple, list)) or len(gem) != 5:
            errors.append(f"العنصر رقم {index}: بنية غير صحيحة")
            continue
        surah, start_ayah, end_ayah, profile_key, _label = gem
        if profile_key not in RECITER_PROFILES:
            errors.append(f"العنصر رقم {index}: ملف القارئ غير معروف ({profile_key})")
            continue
        if surah not in surahs_map:
            errors.append(f"العنصر رقم {index}: السورة غير موجودة ({surah})")
            continue
        total_ayahs = surahs_map[surah].get("numberOfAyahs")
        if (
            not isinstance(total_ayahs, int)
            or not isinstance(start_ayah, int)
            or not isinstance(end_ayah, int)
            or not (1 <= start_ayah <= end_ayah <= total_ayahs)
        ):
            errors.append(
                f"العنصر رقم {index}: مدى الآيات غير صالح ({surah}:{start_ayah}-{end_ayah})، عدد آيات السورة {total_ayahs}"
            )
        identity = (surah, start_ayah, end_ayah, profile_key)
        if identity in seen:
            errors.append(f"العنصر رقم {index}: مقطع مكرر ({identity})")
        seen.add(identity)
        if start_ayah == 1 and surah not in (1, 9) and (profile_key, surah) not in BASMALA_SPLIT:
            unverified_basmala.append(f"{profile_key} - السورة {surah}")

    if errors:
        raise RuntimeError("فشل التحقق من قائمة المقاطع القرآنية:\n- " + "\n- ".join(errors))

    print(f"✅ تم التحقق من حدود {len(CURATED_GEMS)} مقطعاً مقابل بيانات السور.")
    if unverified_basmala:
        print("⚠️ مقاطع الآية الأولى التي لا تملك توثيقاً للبسملة وستُستبعد تلقائياً:")
        for item in unverified_basmala:
            print(f"   - {item}")


def run_daily_batch():
    if not features.check("raqm"):
        raise RuntimeError("دعم تشكيل العربية (libraqm) غير متوفر في Pillow؛ تم الإيقاف لمنع تقطع نص التفسير.")

    surah_response = requests.get("https://api.alquran.cloud/v1/surah", timeout=15)
    surah_response.raise_for_status()
    surah_payload = surah_response.json()
    if surah_payload.get("code") != 200 or not isinstance(surah_payload.get("data"), list):
        raise RuntimeError("تعذر الحصول على بيانات السور بصورة صحيحة؛ تم إيقاف الإنتاج.")
    surahs_map = {s["number"]: s for s in surah_payload["data"]}
    validate_curated_gems(surahs_map)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    history = load_history()
    BATCH_UPLOADERS.clear()

    slots = DAILY_SLOTS[:DAILY_LIMIT]
    batch_by_reciter = load_existing_batch_by_reciter()
    succeeded_count = 0

    for idx, reciter_id in enumerate(slots, start=1):
        print(f"⏳ [{idx}/{DAILY_LIMIT}] جاري تجهيز تلاوة: {reciter_id}...")
        try:
            clip_info = select_and_build_clip(surahs_map, history, reciter_id)
            batch_by_reciter[reciter_id] = clip_info
            succeeded_count += 1
            ordered_batch = [batch_by_reciter[r] for r in slots if r in batch_by_reciter]
            save_batch_atomic(ordered_batch)
            print(f"✅ [{idx}/{DAILY_LIMIT}] {clip_info['reciter_short']} -> {clip_info['file_path']} ({clip_info['duration']}s)")
        except Exception as e:
            print(f"❌ فشل مقطع {reciter_id} (تم الإبقاء على مقطعه السابق إن وُجد): {e}")
            continue

    if succeeded_count == 0:
        raise RuntimeError("فشل توليد جميع المقاطع في هذه الدفعة؛ تم الإبقاء على فيديوهات الدفعة السابقة.")

    final_batch = [batch_by_reciter[r] for r in slots if r in batch_by_reciter]
    save_batch_atomic(final_batch)

    active_files = {os.path.basename(x["file_path"]) for x in final_batch}
    for fname in os.listdir(OUTPUT_DIR):
        fp = os.path.join(OUTPUT_DIR, fname)
        if os.path.isfile(fp) and fname not in active_files:
            try:
                os.remove(fp)
            except OSError:
                pass

    if os.path.exists(WORK_DIR):
        shutil.rmtree(WORK_DIR)

    print(f"🎉 اكتملت الدفعة بنجاح ({succeeded_count}/{DAILY_LIMIT} مقاطع جديدة، الإجمالي بالموقع: {len(final_batch)})!")


if __name__ == "__main__":
    run_daily_batch()
