import os
import json
import shutil
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

# --- إعدادات تيليجرام ---
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "ضع_توكن_البوت_هنا")
ALLOWED_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")  # سنملؤه تلقائياً عند إرسال /start

BATCH_FILE = "pending_batch.json"
APPROVED_DIR = "approved_videos"
os.makedirs(APPROVED_DIR, exist_ok=True)

bot = telebot.TeleBot(BOT_TOKEN)


def get_chat_id():
    if ALLOWED_CHAT_ID:
        return str(ALLOWED_CHAT_ID)
    if os.path.exists("chat_id.txt"):
        with open("chat_id.txt", "r", encoding="utf-8") as f:
            return f.read().strip()
    return None


def is_authorized(chat_id):
    saved_id = get_chat_id()
    return saved_id is not None and str(chat_id) == saved_id


def load_batch():
    if os.path.exists(BATCH_FILE):
        with open(BATCH_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_batch(batch):
    with open(BATCH_FILE, "w", encoding="utf-8") as f:
        json.dump(batch, f, ensure_ascii=False, indent=2)


def build_approval_keyboard(clip_id):
    markup = InlineKeyboardMarkup(row_width=2)
    btn_approve = InlineKeyboardButton("✅ موافقة ونشر", callback_data=f"approve:{clip_id}")
    btn_reject = InlineKeyboardButton("❌ رفض وحذف", callback_data=f"reject:{clip_id}")
    markup.add(btn_approve, btn_reject)
    return markup


def publish_video_hook(clip):
    """نقطة الربط مع منصات النشر (YouTube / TikTok / Instagram)"""
    src_path = clip["file_path"]
    if os.path.exists(src_path):
        dest_path = os.path.join(APPROVED_DIR, os.path.basename(src_path))
        shutil.copy2(src_path, dest_path)
    # هنا سنضيف كود الرفع التلقائي للمنصة في الخطوة الرابعة
    print(f"🚀 تم اعتماد الفيديو للنشر: {clip['surah_name']} ({clip['ayah_range']})")


def send_pending_batch():
    """إرسال الفيديوهات الجاهزة غير المرسلة إلى تيليجرام"""
    chat_id = get_chat_id()
    if not chat_id:
        print("⚠️ أرسل /start للبوت على تيليجرام أولاً حتى يتعرف على حسابك.")
        return

    batch = load_batch()
    sent_count = 0

    for clip in batch:
        if clip.get("status") != "pending" or clip.get("sent_to_telegram"):
            continue

        video_path = clip["file_path"]
        if not os.path.exists(video_path):
            continue

        msg_caption = (
            f"🎬 **{clip['surah_name']}** | الآيات ({clip['ayah_range']})\n"
            f"🎙️ {clip['style']} | ⏱️ {clip['duration']} ثانية\n\n"
            f"📝 **الوصف الجاهز للنشر:**\n{clip['caption']}"
        )

        with open(video_path, "rb") as vf:
            bot.send_video(
                chat_id=chat_id,
                video=vf,
                caption=msg_caption,
                parse_mode="Markdown",
                supports_streaming=True,
                width=1080,
                height=1920,
                reply_markup=build_approval_keyboard(clip["id"]),
                timeout=120
            )

        clip["sent_to_telegram"] = True
        save_batch(batch)
        sent_count += 1

    if sent_count > 0:
        print(f"📲 تم إرسال {sent_count} فيديو إلى تيليجرام بانتظار موافقتك.")


@bot.message_handler(commands=["start"])
def handle_start(message):
    chat_id = str(message.chat.id)
    if not get_chat_id():
        with open("chat_id.txt", "w", encoding="utf-8") as f:
            f.write(chat_id)
        bot.reply_to(
            message,
            f"✅ تم ربط حسابك بنجاح! (ID: `{chat_id}`)\n\n"
            "الأوامر المتاحة:\n"
            "• `/send` لإرسال الفيديوهات الجاهزة حالياً\n"
            "• `/new` لتوليد دفعة جديدة (5 فيديوهات) وإرسالها فوراً",
            parse_mode="Markdown"
        )
        send_pending_batch()
    elif is_authorized(chat_id):
        bot.reply_to(message, "أهلاً بك! البوت شغال وجاهز.\nأرسل `/send` لعرض الفيديوهات أو `/new` لتوليد دفعة جديدة.", parse_mode="Markdown")


@bot.message_handler(commands=["send"])
def handle_send(message):
    if not is_authorized(message.chat.id):
        return
    bot.reply_to(message, "📤 جاري التحقق وإرسال الفيديوهات الجاهزة...")
    send_pending_batch()


@bot.message_handler(commands=["new"])
def handle_new_batch(message):
    if not is_authorized(message.chat.id):
        return
    bot.reply_to(message, "⏳ جاري حذف الدفعة السابقة وتوليد 5 فيديوهات جديدة للمنشاوي... (يستغرق ~دقيقتين)")
    import daily_agent
    daily_agent.run_daily_batch()
    send_pending_batch()


@bot.callback_query_handler(func=lambda call: call.data.startswith(("approve:", "reject:")))
def handle_decision(call):
    if not is_authorized(call.message.chat.id):
        bot.answer_callback_query(call.id, "غير مصرح لك.")
        return

    action, clip_id = call.data.split(":", 1)
    batch = load_batch()
    target_clip = next((c for c in batch if c["id"] == clip_id), None)

    if not target_clip:
        bot.answer_callback_query(call.id, "هذا الفيديو لم يعد موجوداً في القائمة.")
        return

    if action == "approve":
        bot.answer_callback_query(call.id, "✅ جاري اعتماد الفيديو...")
        publish_video_hook(target_clip)
        target_clip["status"] = "approved"
        save_batch(batch)

        new_caption = (
            f"✅ **تمت الموافقة والاعتماد للنشر!**\n"
            f"📖 {target_clip['surah_name']} ({target_clip['ayah_range']})\n\n"
            f"{target_clip['caption']}"
        )
        bot.edit_message_caption(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            caption=new_caption,
            parse_mode="Markdown",
            reply_markup=None
        )

    elif action == "reject":
        bot.answer_callback_query(call.id, "❌ تم رفض الفيديو وحذفه.")
        if os.path.exists(target_clip["file_path"]):
            os.remove(target_clip["file_path"])
        target_clip["status"] = "rejected"
        save_batch(batch)

        bot.edit_message_caption(
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            caption=f"❌ **تم رفض الفيديو وحذفه:** {target_clip['surah_name']} ({target_clip['ayah_range']})",
            parse_mode="Markdown",
            reply_markup=None
        )


if __name__ == "__main__":
    print("🤖 بوت تيليجرام يعمل الآن... افتح البوت على تيليجرام وأرسل /start")
    bot.infinity_polling()