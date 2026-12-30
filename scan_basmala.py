import os
import re
import json
import shutil
import requests
from faster_whisper import WhisperModel
import daily_agent

MAP_FILE = "basmala_map.json"
TMP_SCAN_DIR = "temp_basmala_scan"


def normalize_ar(word):
    word = re.sub(r"[\u064B-\u065F\u0670\u06D6-\u06ED\W_]", "", word or "")
    return word.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ى", "ي").replace("ة", "ه")


def detect_exact_basmala_end(model, clip_wav_path, total_dur):
    segments, _ = model.transcribe(
        clip_wav_path,
        language="ar",
        beam_size=3,
        word_timestamps=True,
        condition_on_previous_text=False,
    )
    words = []
    for seg in segments:
        for w in (seg.words or []):
            clean = normalize_ar(w.word)
            if clean:
                words.append({"text": clean, "start": float(w.start), "end": float(w.end)})

    if len(words) < 4:
        return 0.0

    head = [w["text"] for w in words[:6]]
    has_bism = any(w in ("بسم", "باسم") for w in head[:2])
    raheem_idx = next((i for i in range(2, len(head)) if head[i] in ("الرحيم", "رحيم")), None)

    if not has_bism or raheem_idx is None:
        return 0.0

    raheem_end = words[raheem_idx]["end"]
    if raheem_idx + 1 < len(words) and words[raheem_idx + 1]["start"] > raheem_end:
        split_at = (raheem_end + words[raheem_idx + 1]["start"]) / 2.0
    else:
        split_at = raheem_end + 0.05

    if (total_dur - split_at) < 1.2:
        return 0.0

    return round(split_at, 3)


def main():
    os.makedirs(TMP_SCAN_DIR, exist_ok=True)
    basmala_map = {}
    if os.path.exists(MAP_FILE):
        with open(MAP_FILE, "r", encoding="utf-8") as f:
            basmala_map = json.load(f)

    profiles = list(daily_agent.RECITER_PROFILES.keys())
    print("⏳ جاري تحميل نموذج الفحص الصوتي...")
    model = WhisperModel("base", device="cpu", compute_type="int8")

    for profile_key in profiles:
        base_url = daily_agent.RECITER_PROFILES[profile_key]["url"]
        print(f"🎙️ فحص: {profile_key}")
        for surah in range(2, 115):
            if surah == 9:
                continue
            map_key = f"{profile_key}:{surah}"
            if map_key in basmala_map:
                continue

            mp3_path = os.path.join(TMP_SCAN_DIR, f"{profile_key}_{surah:03d}_001.mp3")
            wav_path = os.path.join(TMP_SCAN_DIR, f"{profile_key}_{surah:03d}_001.wav")
            clip_path = os.path.join(TMP_SCAN_DIR, f"{profile_key}_{surah:03d}_001_clip.wav")
            try:
                r = requests.get(f"{base_url}/{surah:03d}001.mp3", timeout=15)
                if r.status_code != 200 or len(r.content) < 512:
                    continue
                with open(mp3_path, "wb") as f:
                    f.write(r.content)

                total_dur, _ = daily_agent.prepare_clean_ayah_wav(mp3_path, wav_path)
                daily_agent.run_ffmpeg([
                    "ffmpeg", "-y", "-i", wav_path, "-t", "12", "-c", "copy", clip_path
                ])
                basmala_map[map_key] = detect_exact_basmala_end(model, clip_path, total_dur)
            except Exception as e:
                print(f"⚠️ تخطي {map_key}: {e}")
            finally:
                for p in (mp3_path, wav_path, clip_path):
                    if os.path.exists(p):
                        os.remove(p)

        with open(MAP_FILE, "w", encoding="utf-8") as f:
            json.dump(basmala_map, f, ensure_ascii=False, indent=2, sort_keys=True)
        print(f"✅ تم حفظ {profile_key}")

    shutil.rmtree(TMP_SCAN_DIR, ignore_errors=True)
    print("🎉 تم توليد basmala_map.json لجميع القراء الـ 15 بنجاح!")


if __name__ == "__main__":
    main()
