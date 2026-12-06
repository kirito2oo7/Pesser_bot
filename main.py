
import os
import logging
import sqlite3

import telebot
from telebot import types
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from dotenv import load_dotenv
import sys

# =========================================================
# CONFIGURATION
# =========================================================

load_dotenv()

API_KEY = os.getenv("BOT_TOKEN")

if not API_KEY:
    raise ValueError("BOT_TOKEN was not found in .env")

bot = telebot.TeleBot(API_KEY)

DB_NAME = "bot.db"

ADMIN_IDS = [
    1218750814,
    6945876603
]

# Each admin can independently enter broadcast mode.
broadcast_mode = set()

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("bot.log"),
        logging.StreamHandler(sys.stdout)
    ]
    )
logger = logging.getLogger(__name__)

# =========================================================
# DATABASE
# =========================================================

def get_connection():
    return sqlite3.connect(DB_NAME, timeout=10)


def init_database():

    with get_connection() as conn:

        cursor = conn.cursor()

        # Registered users
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                last_name TEXT,
                registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Admins
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS admins (
                user_id INTEGER PRIMARY KEY
            )
        """)

        # Bot settings
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                setting_key TEXT PRIMARY KEY,
                setting_value TEXT
            )
        """)

        # Save admin IDs
        for admin_id in ADMIN_IDS:
            cursor.execute(
                "INSERT OR IGNORE INTO admins (user_id) VALUES (?)",
                (admin_id,)
            )

        # Default bot status
        cursor.execute("""
            INSERT OR IGNORE INTO settings
            (setting_key, setting_value)
            VALUES ('bot_active', '1')
        """)

        conn.commit()


def register_user(user):

    with get_connection() as conn:

        conn.execute("""
            INSERT INTO users (
                user_id,
                username,
                first_name,
                last_name
            )
            VALUES (?, ?, ?, ?)

            ON CONFLICT(user_id) DO UPDATE SET
                username = excluded.username,
                first_name = excluded.first_name,
                last_name = excluded.last_name
        """, (
            user.id,
            user.username,
            user.first_name,
            user.last_name
        ))


def get_all_users():

    with get_connection() as conn:

        cursor = conn.execute(
            "SELECT user_id FROM users"
        )

        return [row[0] for row in cursor.fetchall()]


def get_user_count():

    with get_connection() as conn:

        cursor = conn.execute(
            "SELECT COUNT(*) FROM users"
        )

        return cursor.fetchone()[0]


def is_admin(user_id):

    with get_connection() as conn:

        cursor = conn.execute(
            "SELECT 1 FROM admins WHERE user_id = ?",
            (user_id,)
        )

        return cursor.fetchone() is not None


def get_bot_status():

    with get_connection() as conn:

        cursor = conn.execute("""
            SELECT setting_value
            FROM settings
            WHERE setting_key = 'bot_active'
        """)

        result = cursor.fetchone()

        return result[0] == "1" if result else True


def set_bot_status(status):

    with get_connection() as conn:

        conn.execute("""
            INSERT INTO settings (setting_key, setting_value)
            VALUES ('bot_active', ?)

            ON CONFLICT(setting_key)
            DO UPDATE SET setting_value = excluded.setting_value
        """, ("1" if status else "0",))


# =========================================================
# KEYBOARDS
# =========================================================

def main_keyboard(user_id):

    markup = types.ReplyKeyboardMarkup(
        resize_keyboard=True
    )

    if is_admin(user_id):

        markup.row(
            types.KeyboardButton("📃Xabar yuborish"),
            types.KeyboardButton("🤖Bot holati")
        )

        markup.row(
            types.KeyboardButton("📊Statistika")
        )

    return markup


# =========================================================
# START COMMAND
# =========================================================

@bot.message_handler(commands=["start"])
def start_command(message):

    user = message.from_user

    register_user(user)

    logger.info(
        "User started: %s (@%s)",
        user.id,
        user.username
    )

    bot.send_message(
        message.chat.id,
        "Assalomu alaykum! 👋\n\n"
        "Bu bot o'yin natijalarini qabul qiladi.",
        reply_markup=main_keyboard(user.id)
    )


# =========================================================
# HELP COMMAND
# =========================================================

@bot.message_handler(commands=["help"])
def help_command(message):

    help_text = (
        "ℹ️ Bot haqida yordam\n\n"
        "Ushbu bot o'yin natijalarini qabul qilish uchun "
        "mo'ljallangan.\n\n"
        "❓ Muammo yuzaga keldimi?\n"
        "💡 Taklif yoki maslahatingiz bormi?\n\n"
        "Biz bilan bog'laning:\n"
        "👤 Admin: @kirito_2oo7\n\n"
        "Barcha savol va takliflaringizni yuborishingiz mumkin!"
    )

    bot.send_message(
        message.chat.id,
        help_text,
        disable_web_page_preview=True
    )


# =========================================================
# JOIN CHANNEL COMMAND
# =========================================================

@bot.message_handler(commands=["join"])
def join_command(message):

    keyboard = InlineKeyboardMarkup()

    keyboard.add(
        InlineKeyboardButton(
            text="📢 Kanalga qo'shilish",
            url="https://t.me/Abdugofforov_Firdavs"
        )
    )

    bot.send_message(
        message.chat.id,
        "📢 Bizning Telegram kanalimiz!\n\n"
        "Yangiliklar va boshqa foydali ma'lumotlar "
        "uchun kanalimizga obuna bo'ling.",
        reply_markup=keyboard
    )



# =========================================================
# BOT STATUS
# =========================================================

def show_bot_status(chat_id):

    active = get_bot_status()

    keyboard = InlineKeyboardMarkup()

    if active:

        status_text = "Ishlamoqda 🟢"

        keyboard.add(
            InlineKeyboardButton(
                "🚷Turn off",
                callback_data="stop"
            )
        )

    else:

        status_text = "To'xtatilgan 🔴"

        keyboard.add(
            InlineKeyboardButton(
                "✅Turn on",
                callback_data="start_bot"
            )
        )

    bot.send_message(
        chat_id,
        f"🤖Bot holati: {status_text}",
        reply_markup=keyboard
    )


@bot.message_handler(
    func=lambda m: m.text == "🤖Bot holati"
)
def status_button(message):

    if not is_admin(message.from_user.id):
        return

    show_bot_status(message.chat.id)


@bot.callback_query_handler(
    func=lambda call: call.data in ["stop", "start_bot"]
)
def status_callback(call):

    if not is_admin(call.from_user.id):
        bot.answer_callback_query(
            call.id,
            "Sizda ruxsat yo'q!"
        )
        return

    new_status = call.data == "start_bot"

    set_bot_status(new_status)

    bot.answer_callback_query(
        call.id,
        "Bot holati o'zgartirildi!"
    )

    try:
        bot.edit_message_reply_markup(
            call.message.chat.id,
            call.message.message_id,
            reply_markup=None
        )
    except Exception:
        pass

    show_bot_status(call.message.chat.id)


# =========================================================
# STATISTICS
# =========================================================

@bot.message_handler(
    commands=["stats"]
)
def stats_command(message):

    if not is_admin(message.from_user.id):
        return

    count = get_user_count()

    bot.send_message(
        message.chat.id,
        f"📊 Bot statistikasi\n\n"
        f"👥 Ro'yxatdan o'tgan foydalanuvchilar: {count}\n"
        f"🤖 Bot holati: "
        f"{'Ishlamoqda 🟢' if get_bot_status() else "To'xtatilgan 🔴"}"
    )


@bot.message_handler(
    func=lambda m: m.text == "📊Statistika"
)
def stats_button(message):

    if not is_admin(message.from_user.id):
        return

    count = get_user_count()

    bot.send_message(
        message.chat.id,
        f"📊 Jami foydalanuvchilar: {count}"
    )


# =========================================================
# BROADCAST
# =========================================================

@bot.message_handler(
    func=lambda m: m.text == "📃Xabar yuborish"
)
def start_broadcast(message):

    if not is_admin(message.from_user.id):
        return

    broadcast_mode.add(message.from_user.id)

    bot.send_message(
        message.chat.id,
        "❇️ Yuboriladigan xabarni yuboring.\n\n"
        "Matn, rasm, video, audio, hujjat yoki stiker "
        "yuborishingiz mumkin.\n\n"
        "Bekor qilish uchun /cancel buyrug'ini yuboring."
    )


@bot.message_handler(commands=["cancel"])
def cancel_command(message):

    admin_id = message.from_user.id

    if admin_id in broadcast_mode:

        broadcast_mode.discard(admin_id)

        bot.send_message(
            message.chat.id,
            "❌ Xabar yuborish bekor qilindi."
        )

    else:

        bot.send_message(
            message.chat.id,
            "Hozir faol jarayon mavjud emas."
        )


def broadcast_message(message):

    users = get_all_users()

    success = 0
    failed = 0

    admin_id = message.from_user.id

    for user_id in users:

        # Don't broadcast to administrators
        if is_admin(user_id):
            continue

        try:

            bot.copy_message(
                chat_id=user_id,
                from_chat_id=message.chat.id,
                message_id=message.message_id
            )

            success += 1

        except Exception as e:

            failed += 1

            logger.warning(
                "Broadcast failed for %s: %s",
                user_id,
                e
            )

    broadcast_mode.discard(admin_id)

    bot.send_message(
        message.chat.id,
        "✅ Xabar yuborish yakunlandi!\n\n"
        f"📨 Muvaffaqiyatli: {success}\n"
        f"❌ Yuborilmadi: {failed}"
    )


# =========================================================
# ADMIN REPLY
# =========================================================

def admin_reply(message):

    if message.content_type != "text":
        return False

    lines = message.text.split("\n", 1)

    if len(lines) != 2:
        return False

    user_id_text = lines[0].strip()

    if not user_id_text.isdigit():
        return False

    user_id = int(user_id_text)
    reply_text = lines[1].strip()

    if not reply_text:
        bot.send_message(
            message.chat.id,
            "❌ Javob matni bo'sh."
        )
        return True

    # Only allow replies to registered users
    with get_connection() as conn:

        cursor = conn.execute(
            "SELECT 1 FROM users WHERE user_id = ?",
            (user_id,)
        )

        if cursor.fetchone() is None:

            bot.send_message(
                message.chat.id,
                "❌ Bu foydalanuvchi bazada topilmadi."
            )

            return True

    try:

        bot.send_message(
            user_id,
            reply_text
        )

        bot.send_message(
            message.chat.id,
            "✅ Javob foydalanuvchiga yuborildi."
        )

    except Exception as e:

        logger.error("Reply failed: %s", e)

        bot.send_message(
            message.chat.id,
            "❌ Xabar yuborilmadi. "
            "Foydalanuvchi botni bloklagan bo'lishi mumkin."
        )

    return True


# =========================================================
# MAIN MESSAGE HANDLER
# =========================================================

@bot.message_handler(
    content_types=[
        "text",
        "photo",
        "video",
        "audio",
        "document",
        "sticker",
        "animation",
        "voice",
        "video_note"
    ]
)
def handle_messages(message):

    user = message.from_user
    user_id = user.id

    # Save or update user information
    register_user(user)

    # -----------------------------------------------------
    # ADMIN MESSAGE
    # -----------------------------------------------------

    if is_admin(user_id):

        # Broadcast mode
        if user_id in broadcast_mode:

            broadcast_message(message)
            return

        # Admin reply format:
        # 123456789
        # Hello!

        if admin_reply(message):
            return

        # Admin sent an ordinary message
        bot.send_message(
            message.chat.id,
            "Admin panelidan foydalaning.\n\n"
            "Foydalanuvchiga javob berish uchun:\n"
            "`USER_ID`\n"
            "`Your message`",
            parse_mode="Markdown"
        )

        return

    # -----------------------------------------------------
    # NORMAL USER MESSAGE
    # -----------------------------------------------------

    if not get_bot_status():

        bot.send_message(
            message.chat.id,
            "⛔️ Hozirda natijalarni qabul qilish to'xtatilgan."
        )

        return

    # Send user's message to all admins
    username = (
        f"@{user.username}"
        if user.username
        else "Username mavjud emas"
    )

    for admin_id in ADMIN_IDS:

        try:

            bot.send_message(
                admin_id,
                f"📩 Yangi xabar!\n\n"
                f"👤 Ism: {user.first_name}\n"
                f"🔗 Username: {username}\n"
                f"🆔 User ID: `{user_id}`",
                parse_mode="Markdown"
            )

            bot.copy_message(
                chat_id=admin_id,
                from_chat_id=message.chat.id,
                message_id=message.message_id
            )

        except Exception as e:

            logger.error(
                "Could not forward message to admin %s: %s",
                admin_id,
                e
            )

    bot.send_message(
        message.chat.id,
        "✅ Xabaringiz adminga yuborildi."
    )


# =========================================================
# RUN BOT
# =========================================================

if __name__ == "__main__":

    init_database()

    print("Your bot is running...")

    bot.infinity_polling(
        skip_pending=True,
        timeout=30,
        long_polling_timeout=30
    )
