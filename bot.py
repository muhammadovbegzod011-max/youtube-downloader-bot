import os
import sys
import logging
import telebot
from telebot import types
from yt_dlp import YoutubeDL

# Log tizimini sozlash (Render terminalida jarayonlarni kuzatish uchun)
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    stream=sys.stdout
)
logger = logging.getLogger(__name__)

# Siz taqdim etgan yangi Telegram bot tokeni
BOT_TOKEN = "8728024061:AAFs4Gt7Lti21h83-ysREbQ8aZFhI9JpNxo"
bot = telebot.TeleBot(BOT_TOKEN, parse_mode="HTML")

# Vaqtinchalik videolarni saqlash uchun katalog
DOWNLOAD_DIR = "downloads"
if not os.path.exists(DOWNLOAD_DIR):
    os.makedirs(DOWNLOAD_DIR)

@bot.message_handler(commands=['start', 'help'])
def send_welcome(message: types.Message):
    welcome_text = (
        "<b>👋 Assalomu alaykum!</b>\n\n"
        "Men mutlaqo professional va yangilangan YouTube yuklovchi botman.\n"
        "Menga YouTube video yoki Shorts havolasini yuboring, qolganini menga qo'yib bering!\n\n"
        "<i>Buyruqlar:</i>\n"
        "/start - Botni qayta ishga tushirish\n"
        "/status - Server holatini tekshirish"
    )
    bot.reply_to(message, welcome_text)

@bot.message_handler(commands=['status'])
def check_status(message: types.Message):
    bot.reply_to(message, "🟢 <b>Server holati:</b> Mukammal va xizmatga tayyor!")

@bot.message_handler(func=lambda message: True)
def handle_download_request(message: types.Message):
    url = message.text.strip()
    
    # Faqat YouTube linklarini qabul qilish
    if not any(domain in url for domain in ["youtube.com", "youtu.be", "youtube.com/shorts"]):
        bot.reply_to(message, "⚠️ <b>Xatolik:</b> Iltimos, faqat YouTube yoki Shorts havolasini yuboring!")
        return

    status_msg = bot.reply_to(message, "🔍 <b>Video tahlil qilinmoqda, kuting...</b>")
    logger.info(f"Foydalanuvchi {message.from_user.id} havola yubordi: {url}")

    # Noyob va xavfsiz fayl nomi andozasi
    file_template = os.path.join(DOWNLOAD_DIR, f"{message.from_user.id}_%(id)s.%(ext)s")

    # Bloklanishlarni aylanib o'tuvchi va faqat barqaror MP4 yuklovchi yt-dlp sozlamalari
    ydl_opts = {
        'format': 'best[ext=mp4]/best', 
        'outtmpl': file_template,
        'restrictfilenames': True,
        'noplaylist': True,
        'nocheckcertificate': True,
        'ignoreerrors': False,
        'logtostderr': False,
        'quiet': True,
        'no_warnings': True,
        'default_search': 'auto',
        'source_address': '0.0.0.0',
        'http_headers': {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Sec-Fetch-Mode': 'navigate'
        }
    }

    downloaded_file_path = None

    try:
        # Serverga video yuklash bosqichi
        bot.edit_message_text("📥 <b>Video yuklab olinmoqda...</b>", chat_id=message.chat.id, message_id=status_msg.message_id)
        
        with YoutubeDL(ydl_opts) as ydl:
            info_dict = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info_dict)
            downloaded_file_path = filename

        # Faylni tekshirish
        if not downloaded_file_path or not os.path.exists(downloaded_file_path):
            raise FileNotFoundError("Yuklangan video fayli topilmadi.")

        file_size_mb = os.path.getsize(downloaded_file_path) / (1024 * 1024)
        logger.info(f"Video muvaffaqiyatli yuklandi. Hajmi: {file_size_mb:.2f} MB.")

        # Telegram botlar uchun 50 MB cheklovini nazorat qilish
        if file_size_mb > 49.9:
            bot.edit_message_text(
                f"⚠️ <b>Hajm cheklovi:</b> Video hajmi {file_size_mb:.1f} MB ekan.\n"
                f"Telegram botlar faqat 50 MB gacha bo'lgan videolarni yubora oladi.", 
                chat_id=message.chat.id, message_id=status_msg.message_id
            )
            if os.path.exists(downloaded_file_path):
                os.remove(downloaded_file_path)
            return

        # Videoni Telegram orqali yuborish bosqichi
        bot.edit_message_text("📤 <b>Video Telegram'ga yuklanmoqda...</b>", chat_id=message.chat.id, message_id=status_msg.message_id)
        
        with open(downloaded_file_path, 'rb') as video_file:
            bot.send_video(
                chat_id=message.chat.id,
                video=video_file,
                caption=f"🎥 <b>{info_dict.get('title', 'Video')}</b>\n\n📥 @{bot.get_me().username} orqali yuklab olindi.",
                supports_streaming=True
            )

        # Holat xabarini o'chirish va tozalash
        bot.delete_message(chat_id=message.chat.id, message_id=status_msg.message_id)

    except Exception as e:
        logger.error(f"Yuklashda xatolik: {str(e)}")
        error_msg = str(e)
        
        clean_error = "Yuklash jarayonida noma'lum xatolik yuz berdi."
        if "Sign in to confirm" in error_msg:
            clean_error = "YouTube xavfsizlik cheklovlari tufayli hozir yuklab bo'lmadi. Boshqa videolarni sinab ko'ring."
        elif "Video unavailable" in error_msg:
            clean_error = "Video topilmadi yoki shaxsiy (private) hisoblanadi."
        
        bot.edit_message_text(f"❌ <b>Xatolik yuz berdi:</b>\n<code>{clean_error}</code>", chat_id=message.chat.id, message_id=status_msg.message_id)

    finally:
        # Server xotirasini band qilmaslik uchun vaqtinchalik faylni o'chirish
        if downloaded_file_path and os.path.exists(downloaded_file_path):
            try:
                os.remove(downloaded_file_path)
                logger.info(f"Vaqtinchalik fayl serverdan o'chirildi: {downloaded_file_path}")
            except Exception as cleanup_error:
                logger.error(f"Faylni o'chirishda muammo: {cleanup_error}")

if __name__ == "__main__":
    logger.info("Bot tizimi ishga tushirildi...")
    bot.infinity_polling()
    
