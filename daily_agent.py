import os
import re
import json
import base64
import random
import shutil
import textwrap
import subprocess
import requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter, features

PIXABAY_API_KEY = os.getenv("PIXABAY_API_KEY", "")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_REPO = os.getenv("GITHUB_REPO", "")

DAILY_LIMIT = 5
MIN_VIDEO_SEC = 20.0
MAX_VIDEO_SEC = 75.0
PAD_SEC = 1.2

WATERMARK_TEXT = ""
WORK_DIR = "temp_build"
OUTPUT_DIR = "daily_videos"
HISTORY_FILE = "history.json"
BATCH_FILE = "pending_batch.json"

RECITERS = {
    "murattal": "https://everyayah.com/data/Minshawy_Murattal_128kbps",
    "mujawwad": "https://everyayah.com/data/Minshawy_Mujawwad_192kbps"
}

# مقاطع مكتملة المعنى والقفلة الصوتية (سورة، أول آية، آخر آية، الأسلوب، التصنيف، العنوان)
MINSHAWI_GEMS = [
    # النهاوند
    (31, 12, 13, "mujawwad", "nahawand", "مقام النهاوند - وصايا لقمان"),
    (31, 16, 17, "mujawwad", "nahawand", "مقام النهاوند - يا بني إنها إن تك مثقال حبة"),
    (12, 83, 86, "murattal", "nahawand", "مقام النهاوند - إنما أشكو بثي وحزني إلى الله"),
    (59, 21, 24, "murattal", "nahawand", "مقام النهاوند - لو أنزلنا هذا القرآن على جبل"),
    (59, 22, 24, "mujawwad", "nahawand", "مقام النهاوند - هو الله الذي لا إله إلا هو"),
    (40, 44, 44, "mujawwad", "nahawand", "مقام النهاوند - وأفوض أمري إلى الله"),
    (17, 78, 80, "mujawwad", "nahawand", "مقام النهاوند - أقم الصلاة لدلوك الشمس"),
    (89, 27, 30, "mujawwad", "nahawand", "مقام النهاوند - يا أيتها النفس المطمئنة"),
    (2, 285, 286, "murattal", "nahawand", "مقام النهاوند - خواتيم سورة البقرة"),
    (95, 1, 8,   "murattal", "nahawand", "مقام النهاوند - سورة التين كاملة"),
    (97, 1, 5,   "mujawwad", "nahawand", "مقام النهاوند - سورة القدر كاملة"),
    (103, 1, 3,  "mujawwad", "nahawand", "مقام النهاوند - سورة العصر كاملة"),
    (108, 1, 3,  "mujawwad", "nahawand", "مقام النهاوند - سورة الكوثر كاملة"),
    (112, 1, 4,  "mujawwad", "nahawand", "مقام النهاوند - سورة الإخلاص كاملة"),
    # الحجاز والبياتي والصبا
    (21, 83, 84, "mujawwad", "maqamat_mix", "مقام الحجاز - دعاء أيوب عليه السلام"),
    (21, 87, 88, "mujawwad", "maqamat_mix", "مقام الصبا - دعاء يونس عليه السلام"),
    (39, 53, 53, "mujawwad", "maqamat_mix", "مقام الحجاز - قل يا عبادي الذين أسرفوا"),
    (18, 107, 110, "murattal", "maqamat_mix", "مقام البياتي - خواتيم سورة الكهف"),
    (23, 1, 6,   "mujawwad", "maqamat_mix", "مقام الحجاز - قد أفلح المؤمنون"),
    (93, 1, 11,  "murattal", "maqamat_mix", "مقام البياتي - سورة الضحى كاملة"),
    (94, 1, 8,   "murattal", "maqamat_mix", "مقام البياتي - سورة الشرح كاملة"),
    (1, 1, 7,    "murattal", "maqamat_mix", "مقام البياتي - سورة الفاتحة كاملة"),
    (39, 73, 74, "mujawwad", "maqamat_mix", "مقام الحجاز - وسيق الذين اتقوا ربهم إلى الجنة"),
    (105, 1, 5,  "mujawwad", "maqamat_mix", "مقام البياتي - سورة الفيل كاملة"),
    (106, 1, 4,  "mujawwad", "maqamat_mix", "مقام البياتي - سورة قريش كاملة"),
    (110, 1, 3,  "mujawwad", "maqamat_mix", "مقام الحجاز - سورة النصر كاملة"),
    (113, 1, 5,  "mujawwad", "maqamat_mix", "مقام البياتي - سورة الفلق كاملة"),
    (114, 1, 6,  "mujawwad", "maqamat_mix", "مقام البياتي - سورة الناس كاملة"),
    # المرتل الخاشع
    (25, 63, 67, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - وعباد الرحمن"),
    (26, 78, 85, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - الذي خلقني فهو يهدين"),
    (50, 16, 19, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - ونحن أقرب إليه من حبل الوريد"),
    (56, 88, 96, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - خواتيم الواقعة"),
    (33, 41, 44, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - هو الذي يصلي عليكم وملائكته"),
    (67, 1, 4,   "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - تبارك الذي بيده الملك"),
    (2, 255, 255,"mujawwad", "murattal_khashia", "تلاوة مجودة خاشعة - آية الكرسي"),
    (91, 1, 15,  "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - سورة الشمس كاملة"),
    (99, 1, 8,   "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - سورة الزلزلة كاملة"),
    (100, 1, 11, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - سورة العاديات كاملة"),
    (101, 1, 11, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - سورة القارعة كاملة"),
    (102, 1, 8,  "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - سورة التكاثر كاملة"),
    (104, 1, 9,  "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - سورة الهمزة كاملة"),
    (107, 1, 7,  "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - سورة الماعون كاملة"),
    (109, 1, 6,  "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - سورة الكافرون كاملة"),
]

BG_QUERIES = [
    "dramatic sunset clouds",
    "ocean waves sunset",
    "night sky stars",
    "rain forest mist",
    "mountain clouds sunrise",
    "peaceful nature sky",
    "milky way night",
    "waterfall nature",
    "desert dunes sunset",
    "autumn forest sunlight",
    "calm sea horizon",
    "snowy mountains clouds",
    "moonlight clouds",
    "green valley river",
    "foggy pine forest",
    "golden hour sky"
]

os.makedirs(OUTPUT_DIR, exist_ok=True)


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


def get_audio_duration(file_path):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", file_path
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
    return float(result.stdout.strip())


def analyze_ending_quality(file_path, dur):
    """يفحص نهاية الآية صوتياً: هل انتهت بوقفة نفس نظيفة، وهل سبقها مدّ وقرار صوتي قوي؟"""
    cmd = [
        "ffmpeg", "-hide_banner", "-sseof", "-3.2", "-i", file_path,
        "-af", "silencedetect=noise=-34dB:d=0.18,volumedetect",
        "-f", "null", "-"
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    err = res.stderr or ""
    clip_len = min(3.2, dur)

    ends = [float(x) for x in re.findall(r"silence_end:\s*([0-9.]+)", err)]
    starts = [float(x) for x in re.findall(r"silence_start:\s*([0-9.]+)", err)]

    tail_silence = 0.0
    if ends and (clip_len - ends[-1]) <= 0.16:
        if starts and starts[-1] <= ends[-1]:
            tail_silence = max(0.18, ends[-1] - starts[-1])
        else:
            tail_silence = 0.25
    elif starts and len(starts) > len(ends) and (clip_len - starts[-1]) >= 0.18:
        tail_silence = clip_len - starts[-1]

    if tail_silence <= 0.0:
        return False, 0.0

    mean_m = re.search(r"mean_volume:\s*(-?[0-9.]+)\s*dB", err)
    max_m = re.search(r"max_volume:\s*(-?[0-9.]+)\s*dB", err)
    madd_bonus = 0.0
    if mean_m and max_m:
        mean_v = float(mean_m.group(1))
        max_v = float(max_m.group(1))
        spread = max_v - mean_v
        if mean_v > -23.0 and spread < 14.0:
            madd_bonus = min(3.0, (14.0 - spread) * 0.25)

    cadence_score = min(4.0, tail_silence * 6.0) + madd_bonus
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
    try:
        url = f"https://api.alquran.cloud/v1/ayah/{surah}:{ayah}/ar.muyassar"
        r = requests.get(url, timeout=12)
        if r.status_code == 200:
            raw_text = r.json().get("data", {}).get("text", "")
            clean = re.sub(r"<[^>]+>", "", raw_text).strip()
            return re.sub(r"\s+", " ", clean)
    except Exception:
        pass
    return ""


def prepare_mushaf_overlay(raw_png_path, index, tafsir_text=""):
    src = Image.open(raw_png_path).convert("RGBA")
    _, _, _, a0 = src.getpixel((0, 0))

    if a0 == 0:
        _, _, _, alpha = src.split()
    else:
        gray = src.convert("L")
        alpha = gray.point(lambda p: max(0, min(255, int((232 - p) * 255 / 145))))

    white_layer = Image.new("RGBA", src.size, (255, 255, 255, 255))
    white_layer.putalpha(alpha)

    canvas_w, canvas_h = 1080, 1920
    safe_top = 290
    safe_bottom = 1450
    max_content_h = safe_bottom - safe_top

    target_w = 960
    ratio = target_w / src.width
    target_h = int(src.height * ratio)

    max_ayah_h = 780 if tafsir_text else 1120
    if target_h > max_ayah_h:
        target_h = max_ayah_h
        target_w = int(src.width * (target_h / src.height))

    tafsir_lines = []
    tafsir_font_size = 36
    line_height = 50
    tafsir_gap = 38
    tafsir_block_h = 0

    if tafsir_text:
        for fsize in range(36, 22, -2):
            wrap_w = max(28, int(920 / (fsize * 0.52)))
            lines = textwrap.wrap(tafsir_text, width=wrap_w)
            lh = fsize + 14
            block_h = len(lines) * lh + tafsir_gap
            if target_h + block_h <= max_content_h:
                tafsir_lines = lines
                tafsir_font_size = fsize
                line_height = lh
                tafsir_block_h = block_h
                break
        else:
            tafsir_font_size = 24
            line_height = 36
            tafsir_lines = textwrap.wrap(tafsir_text, width=68)
            tafsir_block_h = len(tafsir_lines) * line_height + tafsir_gap
            if target_h + tafsir_block_h > max_content_h:
                target_h = max(320, max_content_h - tafsir_block_h)
                target_w = int(src.width * (target_h / src.height))

    resized_text = white_layer.resize((target_w, target_h), Image.Resampling.LANCZOS)

    shadow = Image.new("RGBA", resized_text.size, (0, 0, 0, 230))
    shadow.putalpha(resized_text.split()[3])
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=4))

    total_block_h = target_h + tafsir_block_h
    start_y = safe_top + max(0, (max_content_h - total_block_h) // 2)

    canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    if WATERMARK_TEXT:
        wm_font = get_arabic_font(28)
        wm_text = " ".join(list(WATERMARK_TEXT)) if WATERMARK_TEXT.isascii() else WATERMARK_TEXT
        wm_bbox = draw.textbbox((0, 0), wm_text, font=wm_font)
        wm_x = (canvas_w - (wm_bbox[2] - wm_bbox[0])) // 2
        wm_y = 215
        draw.text((wm_x + 2, wm_y + 2), wm_text, font=wm_font, fill=(0, 0, 0, 180))
        draw.text((wm_x, wm_y), wm_text, font=wm_font, fill=(255, 255, 255, 175))

    x = (canvas_w - target_w) // 2
    canvas.paste(shadow, (x + 3, start_y + 4), shadow)
    canvas.paste(resized_text, (x, start_y), resized_text)

    if tafsir_lines:
        t_font = get_arabic_font(tafsir_font_size)
        curr_y = start_y + target_h + tafsir_gap
        for line in tafsir_lines:
            kwargs = {"font": t_font, "direction": "rtl", "language": "ar"}
            bbox = draw.textbbox((0, 0), line, **kwargs)
            line_w = bbox[2] - bbox[0]
            lx = (canvas_w - line_w) // 2
            draw.text((lx + 2, curr_y + 3), line, fill=(0, 0, 0, 235), **kwargs)
            draw.text((lx, curr_y), line, fill=(242, 244, 248, 240), **kwargs)
            curr_y += line_height

    overlay_path = os.path.join(WORK_DIR, f"overlay_{index}.png")
    canvas.save(overlay_path)
    return overlay_path


def probe_exact_range(surah, start_ayah, end_ayah, style, used_set):
    """يحمّل نطاق الآيات المحدد كاملاً ويتحقق أن مدته مناسبة."""
    os.makedirs(WORK_DIR, exist_ok=True)
    base_audio_url = RECITERS[style]
    selected = []
    total_audio_dur = 0.0

    for ayah in range(start_ayah, end_ayah + 1):
        key = f"{style}:{surah}:{ayah}"
        if key in used_set:
            return None
        audio_url = f"{base_audio_url}/{surah:03d}{ayah:03d}.mp3"
        audio_path = os.path.join(WORK_DIR, f"{style}_{surah:03d}_{ayah:03d}.mp3")
        try:
            r = requests.get(audio_url, timeout=15)
            if r.status_code != 200:
                return None
            with open(audio_path, "wb") as f:
                f.write(r.content)
            dur = get_audio_duration(audio_path)
        except Exception:
            return None

        selected.append({"key": key, "ayah": ayah, "audio": audio_path, "duration": dur})
        total_audio_dur += dur

    final_dur = total_audio_dur + PAD_SEC
    if selected and MIN_VIDEO_SEC <= final_dur <= MAX_VIDEO_SEC:
        return selected
    return None


def probe_timed_ayahs(surah, start_ayah, max_ayah_in_surah, style, used_set):
    """يختار أفضل وقفة مدّ وقرار صوتي، ويفضّل المقاطع القصيرة المركّزة (24-45ث) متى اكتملت القفلة."""
    os.makedirs(WORK_DIR, exist_ok=True)
    base_audio_url = RECITERS[style]
    candidates = []
    total_audio_dur = 0.0

    for ayah in range(start_ayah, min(max_ayah_in_surah, start_ayah + 20) + 1):
        key = f"{style}:{surah}:{ayah}"
        if key in used_set:
            break

        audio_url = f"{base_audio_url}/{surah:03d}{ayah:03d}.mp3"
        audio_path = os.path.join(WORK_DIR, f"{style}_{surah:03d}_{ayah:03d}.mp3")
        try:
            r = requests.get(audio_url, timeout=15)
            if r.status_code != 200:
                break
            with open(audio_path, "wb") as f:
                f.write(r.content)
            dur = get_audio_duration(audio_path)
        except Exception:
            break

        if total_audio_dur + dur + PAD_SEC <= MAX_VIDEO_SEC:
            is_end_of_surah = (ayah == max_ayah_in_surah)
            clean_stop, cadence_score = analyze_ending_quality(audio_path, dur)
            if is_end_of_surah:
                clean_stop = True
                cadence_score = max(cadence_score, 5.5)
            candidates.append({
                "key": key,
                "ayah": ayah,
                "audio": audio_path,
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
        cur_dur = sum(x["duration"] for x in candidates[:idx + 1]) + PAD_SEC
        cand = candidates[idx]
        if MIN_VIDEO_SEC <= cur_dur <= MAX_VIDEO_SEC and cand["clean_stop"]:
            if cur_dur <= 45.0:
                brevity_bonus = 3.2
            elif cur_dur <= 58.0:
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


def attach_visuals(surah, timed_items, style):
    result = []
    for idx, item in enumerate(timed_items):
        ayah = item["ayah"]
        img_url = f"https://everyayah.com/data/images_png/{surah}_{ayah}.png"
        raw_img_path = os.path.join(WORK_DIR, f"raw_{surah}_{ayah}.png")
        img_resp = requests.get(img_url, timeout=20)
        img_resp.raise_for_status()
        with open(raw_img_path, "wb") as f:
            f.write(img_resp.content)

        tafsir_text = fetch_tafsir(surah, ayah)
        overlay_path = prepare_mushaf_overlay(raw_img_path, idx, tafsir_text=tafsir_text)

        result.append({
            "key": item["key"],
            "ayah": ayah,
            "overlay": overlay_path,
            "audio": item["audio"],
            "duration": item["duration"]
        })
    return result


def get_valid_video_url(videos_dict):
    for quality in ("medium", "large", "small"):
        vid = videos_dict.get(quality)
        if vid and vid.get("url"):
            return vid["url"], vid.get("width", 0), vid.get("height", 0)
    return None, 0, 0


def fetch_unique_pixabay_video(history, allow_reset=True):
    if not PIXABAY_API_KEY:
        raise RuntimeError("متغير PIXABAY_API_KEY غير مضبوط في إعدادات السيرفر.")

    queries = list(BG_QUERIES)
    random.shuffle(queries)
    used_vids = set(history["used_video_ids"])

    chosen_hit = None
    chosen_url = None

    for query in queries[:5]:
        url = "https://pixabay.com/api/videos/"
        params = {
            "key": PIXABAY_API_KEY,
            "q": query,
            "video_type": "film",
            "safesearch": "true",
            "page": random.randint(1, 15),
            "per_page": 30
        }
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        hits = data.get("hits", [])

        if not hits:
            params["page"] = 1
            resp = requests.get(url, params=params, timeout=15)
            resp.raise_for_status()
            hits = resp.json().get("hits", [])

        random.shuffle(hits)
        for hit in hits:
            if hit["id"] in used_vids:
                continue
            v_url, w, h = get_valid_video_url(hit.get("videos", 
