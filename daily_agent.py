import os
import json
import base64
import random
import shutil
import subprocess
import requests
from PIL import Image, ImageFilter

PIXABAY_API_KEY = os.getenv("PIXABAY_API_KEY", "")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")
GITHUB_REPO = os.getenv("GITHUB_REPO", "")

DAILY_LIMIT = 5
WORK_DIR = "temp_build"
OUTPUT_DIR = "daily_videos"
HISTORY_FILE = "history.json"
BATCH_FILE = "pending_batch.json"

RECITERS = {
    "murattal": "https://everyayah.com/data/Minshawy_Murattal_128kbps",
    "mujawwad": "https://everyayah.com/data/Minshawy_Mujawwad_192kbps"
}

MINSHAWI_GEMS = [
    # النهاوند
    (31, 12, 15, "mujawwad", "nahawand", "مقام النهاوند - وصايا لقمان"),
    (12, 83, 86, "mujawwad", "nahawand", "مقام النهاوند - إنما أشكو بثي وحزني إلى الله"),
    (59, 21, 24, "mujawwad", "nahawand", "مقام النهاوند - لو أنزلنا هذا القرآن على جبل"),
    (40, 41, 44, "mujawwad", "nahawand", "مقام النهاوند - وأفوض أمري إلى الله"),
    (55, 1, 13, "mujawwad", "nahawand", "مقام النهاوند - سورة الرحمن"),
    (17, 78, 82, "mujawwad", "nahawand", "مقام النهاوند - أقم الصلاة لدلوك الشمس"),
    (89, 24, 30, "mujawwad", "nahawand", "مقام النهاوند - يا أيتها النفس المطمئنة"),
    # الحجاز والبياتي والصبا
    (21, 83, 88, "mujawwad", "maqamat_mix", "مقام الحجاز والصبا - دعاء أيوب ويونس"),
    (20, 1, 8,   "mujawwad", "maqamat_mix", "مقام البياتي - طه ما أنزلنا عليك القرآن لتشقى"),
    (39, 53, 55, "mujawwad", "maqamat_mix", "مقام الحجاز - قل يا عبادي الذين أسرفوا"),
    (18, 107, 110, "mujawwad", "maqamat_mix", "مقام البياتي - خواتيم سورة الكهف"),
    (19, 1, 9,   "mujawwad", "maqamat_mix", "مقام الصبا - ذكر رحمت ربك عبده زكريا"),
    (23, 1, 11,  "mujawwad", "maqamat_mix", "مقام الحجاز - قد أفلح المؤمنون"),
    (93, 1, 11,  "mujawwad", "maqamat_mix", "مقام البياتي - سورة الضحى كاملة"),
    # المرتل الخاشع
    (25, 63, 68, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - وعباد الرحمن"),
    (26, 78, 85, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - الذي خلقني فهو يهدين"),
    (50, 16, 22, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - ونحن أقرب إليه من حبل الوريد"),
    (56, 88, 96, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - خواتيم الواقعة"),
    (33, 41, 44, "murattal", "murattal_khashia", "تلاوة مرتلة خاشعة - هو الذي يصلي عليكم وملائكته"),
]

BG_QUERIES = [
    "nature clouds mountains",
    "ocean waves sunset",
    "night sky stars",
    "rain forest mist",
    "desert dunes sunrise",
    "waterfall river nature"
]

os.makedirs(OUTPUT_DIR, exist_ok=True)


def cleanup_previous_batch():
    if os.path.exists(OUTPUT_DIR):
        for filename in os.listdir(OUTPUT_DIR):
            fp = os.path.join(OUTPUT_DIR, filename)
            if os.path.isfile(fp):
                os.remove(fp)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    if os.path.exists(BATCH_FILE):
        os.remove(BATCH_FILE)


def load_history():
    if GITHUB_TOKEN and GITHUB_REPO:
        try:
            url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{HISTORY_FILE}"
            headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
            r = requests.get(url, headers=headers, timeout=15)
            if r.status_code == 200:
                content = base64.b64decode(r.json()["content"]).decode("utf-8")
                data = json.loads(content)
                with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                return data
        except Exception as e:
            print(f"⚠️ تعذر جلب history.json من GitHub: {e}")

    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"used_ayahs": [], "used_video_ids": []}


def save_history(history):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)

    if GITHUB_TOKEN and GITHUB_REPO:
        try:
            url = f"https://api.github.com/repos/{GITHUB_REPO}/contents/{HISTORY_FILE}"
            headers = {"Authorization": f"token {GITHUB_TOKEN}", "Accept": "application/vnd.github.v3+json"}
            get_res = requests.get(url, headers=headers, timeout=15)
            sha = get_res.json().get("sha") if get_res.status_code == 200 else None

            encoded = base64.b64encode(json.dumps(history, ensure_ascii=False, indent=2).encode("utf-8")).decode("utf-8")
            payload = {"message": "Update history.json", "content": encoded}
            if sha:
                payload["sha"] = sha
            requests.put(url, headers=headers, json=payload, timeout=15)
        except Exception as e:
            print(f"⚠️ تعذر حفظ history.json على GitHub: {e}")


def get_audio_duration(file_path):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", file_path
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, text=True, check=True)
    return float(result.stdout.strip())


def prepare_mushaf_overlay(raw_png_path, index):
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
    target_w = 1000
    ratio = target_w / src.width
    target_h = int(src.height * ratio)

    if target_h > 1500:
        target_h = 1500
        target_w = int(src.width * (target_h / src.height))

    resized_text = white_layer.resize((target_w, target_h), Image.Resampling.LANCZOS)

    shadow = Image.new("RGBA", resized_text.size, (0, 0, 0, 220))
    shadow.putalpha(resized_text.split()[3])
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=4))

    canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    x = (canvas_w - target_w) // 2
    y = (canvas_h - target_h) // 2

    canvas.paste(shadow, (x + 3, y + 4), shadow)
    canvas.paste(resized_text, (x, y), resized_text)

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

    overlay_path = prepare_mushaf_overlay(raw_img_path, index)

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
    for quality in ("medium", "large", "small"):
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
    data = requests.get(url, params=params, timeout=15).json()
    hits = data.get("hits", [])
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
    with requests.get(chosen_url, stream=True, timeout=30) as r:
        r.raise_for_status()
        with open(bg_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)

    return bg_path, chosen_hit["id"]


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
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list, "-c", "copy", merged_audio],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )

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
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,eq=brightness=-0.22[bg]"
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
        f"[{audio_input_idx}:a]apad=pad_dur={pad_sec:.2f},afade=t=out:st={afade_start:.2f}:d=0.8[aout]"
    )

    cmd.extend([
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vout]",
        "-map", "[aout]",
        "-t", f"{total_video_dur:.2f}",
        "-r", "30",
        "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        "-c:a", "aac", "-ar", "44100", "-b:a", "192k",
        output_path
    ])

    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    for item in ayahs_data:
        history["used_ayahs"].append(item["key"])
    history["used_video_ids"].append(video_id)
    save_history(history)

    # 5 هاشتاغات فقط بالضبط لرفع الوصول على تيك توك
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

    if unused_in_cat:
        surah_num, start_ayah, end_ayah, style, cat, label = random.choice(unused_in_cat)
        if os.path.exists(WORK_DIR):
            shutil.rmtree(WORK_DIR)
        os.makedirs(WORK_DIR, exist_ok=True)

        ayahs_data = []
        total_dur = 0.0
        for idx, a in enumerate(range(start_ayah, end_ayah + 1)):
            item = fetch_ayah_data(surah_num, a, idx, style=style)
            if total_dur + item["duration"] > 45.0 and len(ayahs_data) >= 1:
                break
            ayahs_data.append(item)
            total_dur += item["duration"]

        return render_video(
            surah_num, surahs_map[surah_num]["name"],
            ayahs_data, style, history, clip_number, category=cat, label=label
        )

    for _ in range(40):
        style = "mujawwad" if clip_number <= 4 else "murattal"
        surah_info = random.choice(surahs_list)
        surah_num = surah_info["number"]
        total_ayahs = surah_info["numberOfAyahs"]
        surah_name = surah_info["name"]

        start_ayah = random.randint(1, max(1, total_ayahs - 1))
        if f"{style}:{surah_num}:{start_ayah}" in used_set:
            continue

        if os.path.exists(WORK_DIR):
            shutil.rmtree(WORK_DIR)
        os.makedirs(WORK_DIR, exist_ok=True)

        ayahs_data = []
        total_dur = 0.0
        curr = start_ayah

        while curr <= total_ayahs and len(ayahs_data) < 5:
            if f"{style}:{surah_num}:{curr}" in used_set:
                break
            item = fetch_ayah_data(surah_num, curr, len(ayahs_data), style=style)
            if item["duration"] > 42.0:
                break
            ayahs_data.append(item)
            total_dur += item["duration"]
            curr += 1
            if total_dur >= 18.0:
                break

        min_ayahs = 1 if style == "mujawwad" else 2
        if len(ayahs_data) >= min_ayahs and 14.0 <= total_dur <= 44.0:
            return render_video(
                surah_num, surah_name,
                ayahs_data, style, history, clip_number, category="auto"
            )

    raise RuntimeError("تعذر إيجاد مقطع مناسب.")


def run_daily_batch():
    surahs_list = requests.get("https://api.alquran.cloud/v1/surah", timeout=15).json()["data"]
    surahs_map = {s["number"]: s for s in surahs_list}

    cleanup_previous_batch()
    history = load_history()
    batch = []

    for i in range(1, DAILY_LIMIT + 1):
        clip_info = select_and_build_clip(surahs_map, surahs_list, history, i)
        batch.append(clip_info)
        print(f"✅ [{i}/{DAILY_LIMIT}] {clip_info['file_path']}")

    with open(BATCH_FILE, "w", encoding="utf-8") as f:
        json.dump(batch, f, ensure_ascii=False, indent=2)

    if os.path.exists(WORK_DIR):
        shutil.rmtree(WORK_DIR)

    print("🎉 اكتملت الدفعة اليومية بنجاح!")


if __name__ == "__main__":
    run_daily_batch()
