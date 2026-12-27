import os, json, daily_agent
os.makedirs('docs/videos', exist_ok=True)
daily_agent.OUTPUT_DIR = os.path.abspath('docs/videos')
daily_agent.BATCH_FILE = os.path.abspath('docs/batch.json')
daily_agent.run_daily_batch()
b = json.load(open(daily_agent.BATCH_FILE, encoding='utf-8')) if os.path.exists(daily_agent.BATCH_FILE) else []
for x in b:
    x['filename'] = os.path.basename(x['file_path'])
dj = json.dumps(b, ensure_ascii=False).replace('</', '<\\/')
q = chr(34)
p = chr(37)
html = (
    '<!DOCTYPE html><html lang=' + q + 'ar' + q + ' dir=' + q + 'rtl' + q + '><head>'
    '<meta charset=' + q + 'UTF-8' + q + '>'
    '<meta name=' + q + 'viewport' + q + ' content=' + q + 'width=device-width,initial-scale=1' + q + '>'
    '<title>تلاوات المنشاوي</title>'
    '<style>'
    'body{font-family:system-ui;background:#0f172a;color:#f8fafc;margin:0;padding:16px}'
    'h1{text-align:center;font-size:1.3rem}'
    '.card{background:#1e293b;border-radius:14px;padding:14px;margin:0 auto 18px;max-width:480px;border:1px solid #334155}'
    'video{width:100' + p + ';max-height:420px;border-radius:10px;background:#000}'
    'textarea{width:100' + p + ';box-sizing:border-box;background:#0f172a;color:#e2e8f0;border:1px solid #334155;border-radius:8px;padding:8px;margin:8px 0;font-family:inherit}'
    '.row{display:flex;gap:8px}'
    'button,a.dl{flex:1;padding:12px;border:none;border-radius:10px;font-weight:bold;font-size:0.9rem;cursor:pointer;text-align:center;text-decoration:none}'
    '.sh{background:#fe2c55;color:#fff;flex:2}'
    '.cp{background:#334155;color:#fff}'
    '.dl{background:#0284c7;color:#fff}'
    '</style></head><body>'
    '<h1>🕌 تلاوات المنشاوي اليومية</h1>'
    '<div id=' + q + 'list' + q + '></div>'
    '<script id=' + q + 'bdata' + q + ' type=' + q + 'application/json' + q + '>' + dj + '</script>'
    '<script>'
    'const B=JSON.parse(document.getElementById(' + q + 'bdata' + q + ').textContent);'
    'const C={};'
    'document.getElementById(' + q + 'list' + q + ').innerHTML=B.map((v,i)=>`'
    '<div class=' + q + 'card' + q + '>'
    '<video controls playsinline preload=' + q + 'metadata' + q + ' src=' + q + 'videos/${v.filename}#t=0.5' + q + '></video>'
    '<h3>📖 ${v.surah_name} (${v.ayah_range})</h3>'
    '<textarea rows=' + q + '4' + q + ' readonly>${v.caption}</textarea>'
    '<div class=' + q + 'row' + q + '>'
    '<button class=' + q + 'sh' + q + ' onclick=' + q + 'sh(${i},this)' + q + '>📲 نشر على تيك توك</button>'
    '<button class=' + q + 'cp' + q + ' onclick=' + q + 'cp(${i},this)' + q + '>📋 نسخ</button>'
    '<a class=' + q + 'dl' + q + ' href=' + q + 'videos/${v.filename}' + q + ' download=' + q + '${v.filename}' + q + '>⬇️ حفظ</a>'
    '</div></div>`).join(' + q + q + ');'
    'async function cp(i,b){await navigator.clipboard.writeText(B[i].caption);b.textContent=' + q + '✅ نُسخ' + q + ';}'
    'async function sh(i,b){'
    'try{await navigator.clipboard.writeText(B[i].caption);}catch(e){}'
    'if(!C[i]){'
    'b.disabled=true;b.textContent=' + q + '⏳ جاري التجهيز...' + q + ';'
    'const r=await fetch(' + q + 'videos/' + q + '+B[i].filename);'
    'if(!r.ok){b.disabled=false;b.textContent=' + q + '❌ الفيديو غير متوفر' + q + ';return;}'
    'const bl=await r.blob();'
    'C[i]=new File([bl],B[i].filename,{type:' + q + 'video/mp4' + q + '});'
    'b.disabled=false;'
    '}'
    'if(navigator.canShare&&navigator.canShare({files:[C[i]]})) {'
    'try{await navigator.share({files:[C[i]],title:B[i].surah_name,text:B[i].caption});b.textContent=' + q + '✅ تم فتح المشاركة' + q + ';return;}'
    'catch(e){if(e.name===' + q + 'NotAllowedError' + q + '){b.textContent=' + q + '🚀 اضغط الآن لاختيار TikTok' + q + ';return;}}'
    '}else{'
    'const a=document.createElement(' + q + 'a' + q + ');a.href=URL.createObjectURL(C[i]);a.download=B[i].filename;a.click();'
    'b.textContent=' + q + '⬇️ حُفظ ونُسخ الوصف' + q + ';'
    '}}'
    '</script></body></html>'
)
open('docs/index.html', 'w', encoding='utf-8').write(html)
