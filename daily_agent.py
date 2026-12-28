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
WATERMARK_TEXT = "@MMINSHAWII"
WORK_DIR = "temp_build"
OUTPUT_DIR = "daily_videos"
HISTORY_FILE = "history.json"
BATCH_FILE = "pending_batch.json"

RECITERS = {
    "murattal": "https://everyayah.com/data/Minshawy_Murattal_128kbps",
    "mujawwad": "https://everyayah.com/data/Minshawy_Mujawwad_192kbps"
}

# مقاطع منتقاة مكتملة المعنى بدايةً ونهايةً
MINSHAWI_GEMS = [
    # النهاوند
    (31, 12, 15, "mujawwad", "nahawand", "مقام النهاوند - وصايا لقمان"),
    (12, 83, 86, "mujawwad", "nahawand", "مقام النهاوند - إنما أشكو بثي وحزني إلى الله"),
    (59, 21, 24, "mujawwad", "nahawand", "مقام النهاوند - لو أنزلنا هذا القرآن على جبل"),
    (40, 41, 44, "mujawwad", "nahawand", "مقام النهاوند - وأفوض أمري إلى الله"),
    (55, 1, 13, "mujawwad", "nahawand", "مقام النهاوند - سورة الرحمن"),
    (17, 78, 82, "mujawwad", "nahawand", "مقام النهاوند - أقم الصلاة لدلوك الشمس"),
    (89, 24, 30, "mujawwad", "nahawand", "مقام النهاوند - يا أيتها النفس المطمئنة"),
    (3, 190, 194, "mujawwad", "nahawand", "مقام النهاوند - إن في خلق السماوات والأرض"),
    (24, 35, 36, "mujawwad", "nahawand", "مقام النهاوند - الله نور السماوات والأرض"),
    (2, 285, 286, "mujawwad", "nahawand", "مقام النهاوند - خواتيم سورة البقرة"),
    (95, 1, 8, "mujawwad", "nahawand", "مقام النهاوند - سورة التين كاملة"),
    (97, 1, 5, "mujawwad", "nahawand", "مقام النهاوند - سورة القدر كاملة"),
    # الحجاز والبياتي والصبا
    (21, 83, 88, "mujawwad", "maqamat_mix", "مقام الحجاز والصبا - دعاء أيوب ويونس"),
    (20, 1, 8,   "mujawwad", "maqamat_mix", "مقام البياتي - طه ما أنزلنا عليك القرآن لتشقى"),
    (39, 53, 55, "mujawwad", "maqamat_mix", "مقام الحجاز - قل يا عبادي الذين أسرفوا"),
    (18, 107, 110, "mujawwad", "maqamat_mix", "مقام البياتي - خواتيم سورة الكهف"),
    (19, 1, 9,   "mujawwad", "maqamat_mix", "مقام الصبا - ذكر رحمت ربك عبده زكريا"),
    (23, 1, 11,  "mujawwad", "maqamat_mix", "مقام الحجاز - قد أفلح المؤمنون"),
    (93, 1, 11,  "mujawwad", "maqamat_mix", "مقام البياتي - سورة الضحى كاملة"),
    (94, 1, 8,   "mujawwad", "maqamat_mix", "مقام البياتي - سورة الشرح كاملة"),
    (1, 1, 7,    "mujawwad", "maqamat_mix", "مقام البياتي - سورة الفاتحة كاملة"),
    (2, 255, 257, "mujawwad", "maqamat_mix", "مقام الحجاز - آية الكرسي"),
    (14, 35, 41, "mujawwad", "maqamat_mix", "مقام الصبا - دعاء إبراهيم عليه السلام"),
    (39, 73, 75, "mujawwad", "maqamat_mix", "مقام الحجاز - وسيق الذين اتقوا ربهم إلى الجنة"),
    # المرتل الخاشع
    (25, 63, 68, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - وعباد الرحمن"),
    (26, 78, 85, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - الذي خلقني فهو يهدين"),
    (50, 16, 22, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - ونحن أقرب إليه من حبل الوريد"),
    (56, 88, 96, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - خواتيم الواقعة"),
    (33, 41, 44, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - هو الذي يصلي عليكم وملائكته"),
    (67, 1, 5,   "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - تبارك الذي بيده الملك"),
    (87, 1, 19,  "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - سورة الأعلى كاملة"),
    (91, 1, 15,  "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - سورة الشمس كاملة"),
    (99, 1, 8,   "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - سورة الزلزلة كاملة"),
    (112, 1, 4,  "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - سورة الإخلاص كاملة"),
]

BG_QUERIES = [
    "dramatic sunset clouds",
    "ocean waves sunset",
    "night sky stars",
    "rain forest mist",
    "mountain clouds sunrise",
    "peaceful nature sky"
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


def fetch_ayah_data(surah, ayah, index, style="murattal"):
    img_url = f"https://everyayah.com/data/images_png/{surah}_{ayah}.png"
    raw_img_path = os.path.join(WORK_DIR, f"raw_{surah}_{ayah}.png")
    img_resp = requests.get(img_url, timeout=20)
    img_resp.raise_for_status()
    with open(raw_img_path, "wb") as f:
        f.write(img_resp.content)

    tafsir_text = fetch_tafsir(surah, ayah)
    overlay_path = prepare_mushaf_overlay(raw_img_path, index, tafsir_text=tafsir_text)

    base_audio_url = RECITERS[style]
    audio_url = f"{base_audio_url}/{surah:03d}{ayah:03d}.mp3"
    audio_path = os.path.join(WORK_DIR, f"{style}_{surah:03d}_{ayah:03d}.mp3")
    audio_resp = requests.get(audio_url, timeout=20)
    audio_resp.raise_for_status()
    with open(audio_path, "wb") as f:
        f.write(audio_resp.content)

    duration = get_audio_duration(audio_path)
    return {
        "key": f"{style}:{surah}:{ayah}",
        "ayah": ayah,
        "overlay": overlay_path,
        "audio": audio_path,
        "duration": duration
    }


def get_valid_video_url(videos_dict):
    for quality in ("large", "medium", "small"):
        vid = videos_dict.get(quality)
        if vid and vid.get("url"):
            return vid["url"], vid.get("width", 0), vid.get("height", 0)
    return None, 0, 0


def fetch_unique_pixabay_video(history):
    if not PIXABAY_API_KEY:
        raise RuntimeError("متغير PIXABAY_API_KEY غير مضبوط في إعدادات السيرفر.")

    query = random.choice(BG_QUERIES)
    url = "https://pixabay.com/api/videos/"
    params = {
        "key": PIXABAY_API_KEY,
        "q": query,
        "video_type": "film",
        "safesearch": "true",
        "page": random.randint(1, 3),
        "per_page": 30
    }
    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    hits = resp.json().get("hits", [])
    random.shuffle(hits)

    chosen_hit = None
    chosen_url = None

    for hit in hits:
        if hit["id"] in history["used_video_ids"]:
            continue
        v_url, w, h = get_valid_video_url(hit.get("videos", {}))
        if not v_url:
            continue
        if h > w:
            chosen_hit = hit
            chosen_url = v_url
            break
        if not chosen_url:
            chosen_hit = hit
            chosen_url = v_url

    if not chosen_url or not chosen_hit:
        raise RuntimeError("لم يتم العثور على فيديو خلفية جديد في Pixabay.")

    bg_path = os.path.join(WORK_DIR, "bg_raw.mp4")
    with requests.get(chosen_url, stream=True, timeout=45) as r:
        r.raise_for_status()
        with open(bg_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)

    return bg_path, chosen_hit["id"]


def run_ffmpeg(cmd):
    try:
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    except subprocess.CalledProcessError as e:
        err_tail = (e.stderr or "")[-600:]
        raise RuntimeError(f"فشل أمر FFmpeg:\n{err_tail}")


def render_video(surah_num, surah_name, ayahs_data, style, history, clip_number, category="auto", label=""):
    start_ayah = ayahs_data[0]["ayah"]
    end_ayah = ayahs_data[-1]["ayah"]
    display_label = label or ("تلاوة مجودة خاشعة" if style == "mujawwad" else "تلاوة مرتلة خاشعة")

    bg_video, video_id = fetch_unique_pixabay_video(history)

    concat_list = os.path.join(WORK_DIR, "audio_list.txt")
    with open(concat_list, "w", encoding="utf-8") as f:
        for item in ayahs_data:
            safe_path = os.path.abspath(item["audio"]).replace("\\", "/")
            f.write(f"file '{safe_path}'\n")

    merged_audio = os.path.join(WORK_DIR, "merged_audio.mp3")
    run_ffmpeg(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list, "-c", "copy", merged_audio])

    timings = []
    t_cursor = 0.0
    for item in ayahs_data:
        timings.append((t_cursor, t_cursor + item["duration"]))
        t_cursor += item["duration"]

    actual_audio_dur = get_audio_duration(merged_audio)
    pad_sec = 1.5
    total_video_dur = max(t_cursor, actual_audio_dur) + pad_sec
    fade_start = max(0.0, total_video_dur - 1.0)
    afade_start = max(0.0, total_video_dur - 0.8)

    output_filename = f"minshawi_{style}_s{surah_num}_a{start_ayah}_{end_ayah}.mp4"
    output_path = os.path.join(OUTPUT_DIR, output_filename)

    cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", bg_video]
    for item in ayahs_data:
        cmd.extend(["-i", item["overlay"]])
    cmd.extend(["-i", merged_audio])

    filter_parts = [
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,eq=brightness=-0.24:saturation=1.08[bg]"
    ]

    last_v = "bg"
    for idx, (start_t, end_t) in enumerate(timings):
        next_v = f"v{idx}"
        img_input = idx + 1
        effective_end = total_video_dur if idx == len(timings) - 1 else end_t
        filter_parts.append(
            f"[{last_v}][{img_input}:v]overlay=0:0:enable='between(t,{start_t:.2f},{effective_end:.2f})'[{next_v}]"
        )
        last_v = next_v

    filter_parts.append(f"[{last_v}]fade=t=out:st={fade_start:.2f}:d=1.0[vout]")

    audio_input_idx = len(ayahs_data) + 1
    filter_parts.append(
        f"[{audio_input_idx}:a]aecho=0.85:0.90:55:0.22,apad=pad_dur={pad_sec:.2f},afade=t=out:st={afade_start:.2f}:d=0.8[aout]"
    )

    cmd.extend([
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vout]",
        "-map", "[aout]",
        "-t", f"{total_video_dur:.2f}",
        "-r", "30",
        "-c:v", "libx264", "-crf", "24", "-maxrate", "3500k", "-bufsize", "7000k",
        "-preset", "medium", "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        "-c:a", "aac", "-ar", "44100", "-b:a", "192k",
        output_path
    ])

    run_ffmpeg(cmd)

    # حارس حجم تلقائي: يضمن بقاء أي فيديو دائماً دون 48MB (بعيداً عن حد GitHub الصارم 100MB)
    max_bytes = 48 * 1024 * 1024
    if os.path.getsize(output_path) > max_bytes:
        target_v_kbps = max(1200, int((44 * 1024 * 8) / total_video_dur) - 192)
        compressed_path = os.path.join(WORK_DIR, "compressed.mp4")
        run_ffmpeg([
            "ffmpeg", "-y", "-i", output_path,
            "-c:v", "libx264", "-b:v", f"{target_v_kbps}k",
            "-maxrate", f"{target_v_kbps}k", "-bufsize", f"{target_v_kbps * 2}k",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-c:a", "copy", compressed_path
        ])
        shutil.move(compressed_path, output_path)

    for item in ayahs_data:
        history["used_ayahs"].append(item["key"])
    history["used_video_ids"].append(video_id)
    save_history(history)

    if category == "nahawand":
        hashtags = ["#قرآن", "#المنشاوي", "#نهاوند", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    elif style == "mujawwad":
        hashtags = ["#قرآن", "#المنشاوي", "#المنشاوي_مجود", "#تلاوات_خاشعة", "#القرآن_الكريم"]
    else:
        hashtags = ["#قرآن", "#المنشاوي", "#راحة_نفسية", "#تلاوات_خاشعة", "#القرآن_الكريم"]

    tags_str = " ".join(hashtags[:5])

    caption = (
        f"تلاوة خاشعة بصوت الشيخ محمد صديق المنشاوي 🤍\n"
        f"📖 {surah_name} | الآيات ({start_ayah} - {end_ayah})\n\n"
        f"{tags_str}"
    )

    return {
        "id": f"{style}_s{surah_num}_a{start_ayah}_{end_ayah}",
        "file_path": output_path,
        "surah_name": surah_name,
        "ayah_range": f"{start_ayah}-{end_ayah}",
        "style": display_label,
        "duration": round(total_video_dur, 1),
        "caption": caption,
        "status": "pending"
    }


def select_and_build_clip(surahs_map, surahs_list, history, clip_number):
    used_set = set(history["used_ayahs"])

    if clip_number in (1, 2):
        target_cat = "nahawand"
    elif clip_number in (3, 4):
        target_cat = "maqamat_mix"
    else:
        target_cat = "murattal_khashia"

    unused_in_cat = [
        g for g in MINSHAWI_GEMS
        if g[4] == target_cat and f"{g[3]}:{g[0]}:{g[1]}" not in used_set
    ]
    if not unused_in_cat:
        unused_in_cat = [g for g in MINSHAWI_GEMS if f"{g[3]}:{g[0]}:{g[1]}" not in used_set]

    if unused_in_cat:
        surah_num, start_ayah, end_ayah, style, cat, label = random.choice(unused_in_cat)
        if os.path.exists(WORK_DIR):
            shutil.rmtree(WORK_DIR)
        os.makedirs(WORK_DIR, exist_ok=True)

        ayahs_data = [
            fetch_ayah_data(surah_num, a, idx, style=style)
            for idx, a in enumerate(range(start_ayah, end_ayah + 1))
        ]

        return render_video(
            surah_num, surahs_map[surah_num]["name"],
            ayahs_data, style, history, clip_number, category=cat, label=label
        )

    short_surahs = [s for s in surahs_list if 78 <= s["number"] <= 114 and s["numberOfAyahs"] <= 19]
    random.shuffle(short_surahs)
    style = "mujawwad" if clip_number <= 4 else "murattal"

    for s_info in short_surahs:
        surah_num = s_info["number"]
        if f"{style}:{surah_num}:1" in used_set:
            continue
        if os.path.exists(WORK_DIR):
            shutil.rmtree(WORK_DIR)
        os.makedirs(WORK_DIR, exist_ok=True)

        ayahs_data = [
            fetch_ayah_data(surah_num, a, idx, style=style)
            for idx, a in enumerate(range(1, s_info["numberOfAyahs"] + 1))
        ]
        return render_video(
            surah_num, s_info["name"],
            ayahs_data, style, history, clip_number, category="auto", label=f"{s_info['name']} كاملة"
        )

    raise RuntimeError("اكتملت جميع المقاطع والسور القصيرة في القائمة؛ أضف مقاطع جديدة إلى MINSHAWI_GEMS.")


def run_daily_batch():
    if not features.check("raqm"):
        raise RuntimeError("دعم تشكيل العربية (libraqm) غير متوفر في Pillow؛ تم الإيقاف لمنع تقطع نص التفسير.")

    surahs_list = requests.get("https://api.alquran.cloud/v1/surah", timeout=15).json()["data"]
    surahs_map = {s["number"]: s for s in surahs_list}

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    history = load_history()
    batch = []

    for i in range(1, DAILY_LIMIT + 1):
        try:
            clip_info = select_and_build_clip(surahs_map, surahs_list, history, i)
            batch.append(clip_info)
            with open(BATCH_FILE, "w", encoding="utf-8") as f:
                json.dump(batch, f, ensure_ascii=False, indent=2)
            print(f"✅ [{i}/{DAILY_LIMIT}] {clip_info['file_path']}")
        except Exception as e:
            print(f"❌ فشل المقطع {i}: {e}")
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
