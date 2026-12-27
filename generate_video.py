import os
import subprocess
import requests
from PIL import Image, ImageFilter

# --- الإعدادات الأساسية ---
PIXABAY_API_KEY = "59413167-29533d03d0c4085b43c69d871"
WORK_DIR = "temp_build"
OUTPUT_VIDEO = "minshawi_sample.mp4"

os.makedirs(WORK_DIR, exist_ok=True)


def get_audio_duration(file_path):
    """حساب مدة ملف الصوت بالثواني بدقة عبر ffprobe"""
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", file_path
    ]
    result = subprocess.run(cmd, stdout=subprocess.PIPE, text=True, check=True)
    return float(result.stdout.strip())


def prepare_mushaf_overlay(raw_png_path, index):
    """تحويل صورة الآية من المصحف إلى خط أبيض شفاف بعرض الشاشة مع ظل واضح"""
    src = Image.open(raw_png_path).convert("RGBA")
    _, _, _, a0 = src.getpixel((0, 0))

    if a0 == 0:
        # إذا كانت الخلفية شفافة أصلاً، نحول لون الخط فقط إلى أبيض ناصع
        _, _, _, alpha = src.split()
    else:
        # إزالة الخلفية الكريمية وتحويل الحبر الداكن إلى شفافية ناعمة
        gray = src.convert("L")
        alpha = gray.point(lambda p: max(0, min(255, int((232 - p) * 255 / 145))))

    white_layer = Image.new("RGBA", src.size, (255, 255, 255, 255))
    white_layer.putalpha(alpha)

    # تحجيم الصورة لتملأ عرض الشاشة أفقياً (1000px من أصل 1080px)
    canvas_w, canvas_h = 1080, 1920
    target_w = 1000
    ratio = target_w / src.width
    target_h = int(src.height * ratio)

    if target_h > 1500:
        target_h = 1500
        target_w = int(src.width * (target_h / src.height))

    resized_text = white_layer.resize((target_w, target_h), Image.Resampling.LANCZOS)

    # إنشاء ظل أسود ناعم خلف الآية لضمان وضوحها فوق السحب والجبال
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


def fetch_ayah_data(surah, ayah, index):
    """جلب صورة الآية بالخط العثماني وصوت الشيخ المنشاوي"""
    # 1. تحميل صورة الآية الرسمية من EveryAyah
    img_url = f"https://everyayah.com/data/images_png/{surah}_{ayah}.png"
    raw_img_path = os.path.join(WORK_DIR, f"raw_{surah}_{ayah}.png")
    img_resp = requests.get(img_url, timeout=20)
    img_resp.raise_for_status()
    with open(raw_img_path, "wb") as f:
        f.write(img_resp.content)

    overlay_path = prepare_mushaf_overlay(raw_img_path, index)

    # 2. تحميل صوت المنشاوي (مرتل 128kbps)
    audio_url = f"https://everyayah.com/data/Minshawy_Murattal_128kbps/{surah:03d}{ayah:03d}.mp3"
    audio_path = os.path.join(WORK_DIR, f"{surah:03d}_{ayah:03d}.mp3")
    audio_resp = requests.get(audio_url, timeout=20)
    audio_resp.raise_for_status()
    with open(audio_path, "wb") as f:
        f.write(audio_resp.content)

    duration = get_audio_duration(audio_path)
    return {"overlay": overlay_path, "audio": audio_path, "duration": duration}


def get_valid_video_url(videos_dict):
    """اختيار أفضل رابط فيديو متاح من Pixabay"""
    for quality in ("medium", "large", "small"):
        vid = videos_dict.get(quality)
        if vid and vid.get("url"):
            return vid["url"], vid.get("width", 0), vid.get("height", 0)
    return None, 0, 0


def fetch_pixabay_video(query="nature clouds mountains"):
    """تحميل فيديو خلفية مجاني عالي الدقة من Pixabay"""
    url = "https://pixabay.com/api/videos/"
    params = {
        "key": PIXABAY_API_KEY,
        "q": query,
        "video_type": "film",
        "safesearch": "true",
        "per_page": 20
    }
    data = requests.get(url, params=params, timeout=15).json()
    hits = data.get("hits", [])
    if not hits:
        raise RuntimeError("لم يتم العثور على فيديوهات مطابقة في Pixabay.")

    chosen_url = None
    fallback_url = None

    for hit in hits:
        v_url, w, h = get_valid_video_url(hit.get("videos", {}))
        if not v_url:
            continue
        if not fallback_url:
            fallback_url = v_url
        if h > w:
            chosen_url = v_url
            break

    final_url = chosen_url or fallback_url
    if not final_url:
        raise RuntimeError("لم يتم العثور على رابط تحميل صالح من Pixabay.")

    bg_path = os.path.join(WORK_DIR, "bg_raw.mp4")
    with requests.get(final_url, stream=True, timeout=30) as r:
        r.raise_for_status()
        with open(bg_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=8192):
                f.write(chunk)
    return bg_path


def build_quran_reel(surah, start_ayah, end_ayah):
    print("1. جاري جلب التلاوة وصور المصحف العثمانية...")
    ayahs = [
        fetch_ayah_data(surah, a, idx)
        for idx, a in enumerate(range(start_ayah, end_ayah + 1))
    ]

    print("2. جاري تحميل فيديو الخلفية من Pixabay...")
    bg_video = fetch_pixabay_video("nature clouds mountains")

    concat_list = os.path.join(WORK_DIR, "audio_list.txt")
    with open(concat_list, "w", encoding="utf-8") as f:
        for item in ayahs:
            safe_path = os.path.abspath(item["audio"]).replace("\\", "/")
            f.write(f"file '{safe_path}'\n")

    merged_audio = os.path.join(WORK_DIR, "merged_audio.mp3")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list, "-c", "copy", merged_audio],
        check=True
    )

    timings = []
    current_time = 0.0
    for item in ayahs:
        timings.append((current_time, current_time + item["duration"]))
        current_time += item["duration"]

    print("3. جاري دمج الفيديو والصوت والآيات عبر FFmpeg...")
    cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", bg_video]
    for item in ayahs:
        cmd.extend(["-i", item["overlay"]])
    cmd.extend(["-i", merged_audio])

    filter_parts = [
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,eq=brightness=-0.22[bg]"
    ]

    last_v = "bg"
    for idx, (start_t, end_t) in enumerate(timings):
        next_v = f"v{idx}"
        img_input = idx + 1
        filter_parts.append(
            f"[{last_v}][{img_input}:v]overlay=0:0:enable='between(t,{start_t:.2f},{end_t:.2f})'[{next_v}]"
        )
        last_v = next_v

    audio_input_idx = len(ayahs) + 1
    cmd.extend([
        "-filter_complex", ";".join(filter_parts),
        "-map", f"[{last_v}]",
        "-map", f"{audio_input_idx}:a",
        "-t", f"{current_time:.2f}",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        OUTPUT_VIDEO
    ])

    subprocess.run(cmd, check=True)
    print(f"تم إنشاء الفيديو بنجاح: {OUTPUT_VIDEO}")


if __name__ == "__main__":
    build_quran_reel(surah=67, start_ayah=1, end_ayah=4)