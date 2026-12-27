import os, json, daily_agent
os.makedirs('output_videos', exist_ok=True)
daily_agent.OUTPUT_DIR = os.path.abspath('output_videos')
daily_agent.BATCH_FILE = os.path.join(daily_agent.OUTPUT_DIR, 'batch_info.json')
daily_agent.run_daily_batch()
if os.path.exists(daily_agent.BATCH_FILE):
    b = json.load(open(daily_agent.BATCH_FILE, encoding='utf-8'))
    open('output_videos/captions.txt', 'w', encoding='utf-8').write(chr(10).join([x['surah_name'] + ' (' + x['ayah_range'] + ')' + chr(10) + x['caption'] + chr(10) for x in b]))
