if not chosen_url or not chosen_hit:
        if allow_reset and history["used_video_ids"]:
            print("🔄 تم استخدام جميع خلفيات Pixabay المتاحة، جاري تجديد القائمة تلقائياً...")
            history["used_video_ids"] = []
            save_history(history)
            return fetch_unique_pixabay_video(history, allow_reset=False)
        raise RuntimeError("لم يتم العثور على فيديو خلفية في Pixabay.")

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
    total_video_dur = min(MAX_VIDEO_SEC, max(t_cursor, actual_audio_dur) + PAD_SEC)
    fade_start = max(0.0, total_video_dur - 0.9)
    afade_start = max(0.0, total_video_dur - 0.7)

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

    filter_parts.append(f"[{last_v}]fade=t=out:st={fade_start:.2f}:d=0.9[vout]")

    audio_input_idx = len(ayahs_data) + 1
    filter_parts.append(
        f"[{audio_input_idx}:a]aecho=0.85:0.90:55:0.22,apad=pad_dur={PAD_SEC:.2f},afade=t=out:st={afade_start:.2f}:d=0.7[aout]"
    )

    cmd.extend([
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vout]",
        "-map", "[aout]",
        "-t", f"{total_video_dur:.2f}",
        "-r", "30",
        "-c:v", "libx264", "-crf", "23", "-maxrate", "2800k", "-bufsize", "5600k",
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


def select_and_build_clip(surahs_map, surahs_list, history, clip_number, allow_reset=True):
    used_set = set(history["used_ayahs"])

    if clip_number in (1, 2):
        target_cat = "nahawand"
    elif clip_number in (3, 4):
        target_cat = "maqamat_mix"
    else:
        target_cat = "murattal_khashia"

    cat_gems = [g for g in MINSHAWI_GEMS if g[4] == target_cat and f"{g[3]}:{g[0]}:{g[1]}" not in used_set]
    other_gems = [g for g in MINSHAWI_GEMS if g[4] != target_cat and f"{g[3]}:{g[0]}:{g[1]}" not in used_set]
    random.shuffle(cat_gems)
    random.shuffle(other_gems)

    for surah_num, start_ayah, end_ayah, style, cat, label in (cat_gems + other_gems):
        if os.path.exists(WORK_DIR):
            shutil.rmtree(WORK_DIR)
        os.makedirs(WORK_DIR, exist_ok=True)

        timed = probe_exact_range(surah_num, start_ayah, end_ayah, style, used_set)
        if timed:
            ayahs_data = attach_visuals(surah_num, timed, style)
            return render_video(
                surah_num, surahs_map[surah_num]["name"],
                ayahs_data, style, history, clip_number, category=cat, label=label
            )

    all_surahs = list(surahs_list)
    random.shuffle(all_surahs)
    preferred_style = "mujawwad" if clip_number <= 3 else "murattal"

    for s_info in all_surahs:
        surah_num = s_info["number"]
        max_ayahs = s_info["numberOfAyahs"]
        candidate_starts = list(range(1, max_ayahs + 1))
        random.shuffle(candidate_starts)

        for start_ayah in candidate_starts[:20]:
            for style in (preferred_style, "murattal"):
                if f"{style}:{surah_num}:{start_ayah}" in used_set:
                    continue
                if os.path.exists(WORK_DIR):
                    shutil.rmtree(WORK_DIR)
                os.makedirs(WORK_DIR, exist_ok=True)

                timed = probe_timed_ayahs(surah_num, start_ayah, max_ayahs, style, used_set)
                if timed:
                    ayahs_data = attach_visuals(surah_num, timed, style)
                    return render_video(
                        surah_num, s_info["name"],
                        ayahs_data, style, history, clip_number, category="auto"
                    )

    if allow_reset and history["used_ayahs"]:
        print("🔄 اكتملت دورة القرآن بالكامل! جاري بدء دورة جديدة تلقائياً...")
        history["used_ayahs"] = []
        save_history(history)
        return select_and_build_clip(surahs_map, surahs_list, history, clip_number, allow_reset=False)

    raise RuntimeError("تعذر توليد مقطع جديد في هذه المحاولة.")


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
            print(f"✅ [{i}/{DAILY_LIMIT}] {clip_info['file_path']} ({clip_info['duration']}s)")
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
