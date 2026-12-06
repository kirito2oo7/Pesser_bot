import os
import logging
from contextlib import contextmanager
import sys

import psycopg2
import telebot

from telebot import types
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from dotenv import load_dotenv


# =========================================================
# 1. CONFIGURATION
# =========================================================

load_dotenv()

API_KEY = os.getenv("BOT_TOKEN")

if not API_KEY:
    raise ValueError("BOT_TOKEN not found in .env")

bot = telebot.TeleBot(API_KEY)

DB_CONFIG = {
    "host": os.getenv("DB_HOST"),
    "port": os.getenv("DB_PORT", "5432"),
    "database": os.getenv("DB_NAME"),
    "user": os.getenv("DB_USER"),
    "password": os.getenv("DB_PASSWORD"),
    "connect_timeout": 10
}

# Check database configuration
required_db_values = ["host", "database", "user", "password"]

for key in required_db_values:
    if not DB_CONFIG.get(key):
        raise ValueError(f"Missing database configuration: {key}")

# Admin Telegram IDs
ADMIN_IDS = [
    1218750814,
    6945876603
]

# Channel link
CHANNEL_URL = "https://t.me/Abdugofforov_Firdavs"

# Admin contact
ADMIN_USERNAME = "@kirito_2oo7"

# Each admin has an independent broadcast mode
broadcast_mode = set()


# =========================================================
# 2. LOGGING
# =========================================================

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
# 3. DATABASE CONNECTION
# =========================================================

@contextmanager
def get_connection():

    conn = psycopg2.connect(**DB_CONFIG)

    try:
        yield conn
        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# =========================================================
# 4. DATABASE INITIALIZATION
# =========================================================

def init_database():

    with get_connection() as conn:

        with conn.cursor() as cursor:

            # Users table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id BIGINT PRIMARY KEY,
                    username TEXT,
                    first_name TEXT,
                    last_name TEXT,
                    registered_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

            # Admins table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS admins (
                    user_id BIGINT PRIMARY KEY
                )
            """)

            # Bot settings table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    setting_key TEXT PRIMARY KEY,
                    setting_value TEXT
                )
            """)

            # Insert administrators
            for admin_id in ADMIN_IDS:

                cursor.execute("""
                    INSERT INTO admins (user_id)
                    VALUES (%s)
                    ON CONFLICT (user_id) DO NOTHING
                """, (admin_id,))

            # Default bot status
            cursor.execute("""
                INSERT INTO settings (
                    setting_key,
                    setting_value
                )
                VALUES ('bot_active', '1')

                ON CONFLICT (setting_key) DO NOTHING
            """)

    logger.info("PostgreSQL database initialized successfully.")


# =========================================================
# 5. DATABASE FUNCTIONS
# =========================================================

def register_user(user):

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""
                INSERT INTO users (
                    user_id,
                    username,
                    first_name,
                    last_name
                )
                VALUES (%s, %s, %s, %s)

                ON CONFLICT (user_id)
                DO UPDATE SET
                    username = EXCLUDED.username,
                    first_name = EXCLUDED.first_name,
                    last_name = EXCLUDED.last_name
            """, (
                user.id,
                user.username,
                user.first_name,
                user.last_name
            ))


def get_all_users():

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""
                SELECT user_id
                FROM users
                WHERE user_id NOT IN (
                    SELECT user_id FROM admins
                )
            """)

            return [row[0] for row in cursor.fetchall()]


def get_user_count():

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("SELECT COUNT(*) FROM users")

            return cursor.fetchone()[0]


def is_registered(user_id):

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""
                SELECT 1 FROM users
                WHERE user_id = %s
            """, (user_id,))

            return cursor.fetchone() is not None


def is_admin(user_id):

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""
                SELECT 1 FROM admins
                WHERE user_id = %s
            """, (user_id,))

            return cursor.fetchone() is not None


def get_admin_ids():

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("SELECT user_id FROM admins")

            return [row[0] for row in cursor.fetchall()]


def get_bot_status():

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""
                SELECT setting_value
                FROM settings
                WHERE setting_key = 'bot_active'
            """)

            result = cursor.fetchone()

            return result[0] == "1" if result else True


def set_bot_status(status):

    with get_connection() as conn:

        with conn.cursor() as cursor:

            cursor.execute("""
                INSERT INTO settings (
                    setting_key,
                    setting_value
                )
                VALUES ('bot_active', %s)

                ON CONFLICT (setting_key)
                DO UPDATE SET
                    setting_value = EXCLUDED.setting_value
            """, ("1" if status else "0",))


# =========================================================
# 6. KEYBOARDS
# =========================================================

def main_keyboard(user_id):

    if not is_admin(user_id):
        return None

    markup = types.ReplyKeyboardMarkup(
        resize_keyboard=True
    )

    markup.row(
        types.KeyboardButton("📃Xabar yuborish"),
        types.KeyboardButton("🤖Bot holati")
    )

    markup.row(
        types.KeyboardButton("📊Statistika")
    )

    return markup


# =========================================================
# 7. START COMMAND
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
        "Bu bot o'yin natijalarini qabul qiladi.\n\n"
        "ℹ️ Yordam: /help\n"
        "📢 Kanal: /join",
        reply_markup=main_keyboard(user.id)
    )


# =========================================================
# 8. HELP COMMAND
# =========================================================

@bot.message_handler(commands=["help"])
def help_command(message):

    help_text = (
        "ℹ️ Bot haqida yordam\n\n"
        "Ushbu bot o'yin natijalarini qabul qilish "
        "uchun mo'ljallangan.\n\n"
        "❓ Muammo yuzaga keldimi?\n"
        "💡 Taklif yoki maslahatingiz bormi?\n\n"
        "Biz bilan bog'laning:\n"
        f"👤 Admin: {ADMIN_USERNAME}\n\n"
        "Barcha savol va takliflaringizni yuborishingiz mumkin!"
    )

    bot.send_message(
        message.chat.id,
        help_text,
        disable_web_page_preview=True
    )


# =========================================================
# 9. JOIN COMMAND
# =========================================================

@bot.message_handler(commands=["join"])
def join_command(message):

    keyboard = InlineKeyboardMarkup()

    keyboard.add(
        InlineKeyboardButton(
            text="📢 Kanalga qo'shilish",
            url=CHANNEL_URL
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
# 10. BOT STATUS
# =========================================================

def show_bot_status(chat_id, message_id=None):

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

    text = f"🤖Bot holati: {status_text}"

    if message_id is None:

        bot.send_message(
            chat_id,
            text,
            reply_markup=keyboard
        )

    else:

        bot.edit_message_text(
            text,
            chat_id,
            message_id,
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

    show_bot_status(
        call.message.chat.id,
        call.message.message_id
    )


# =========================================================
# 11. STATISTICS
# =========================================================

@bot.message_handler(commands=["stats"])
def stats_command(message):

    if not is_admin(message.from_user.id):
        return

    send_statistics(message.chat.id)


@bot.message_handler(
    func=lambda m: m.text == "📊Statistika"
)
def stats_button(message):

    if not is_admin(message.from_user.id):
        return

    send_statistics(message.chat.id)


def send_statistics(chat_id):

    count = get_user_count()

    status = (
        "Ishlamoqda 🟢"
        if get_bot_status()
        else "To'xtatilgan 🔴"
    )

    bot.send_message(
        chat_id,
        "📊 Bot statistikasi\n\n"
        f"👥 Jami foydalanuvchilar: {count}\n"
        f"🤖 Bot holati: {status}"
    )


# =========================================================
# 12. BROADCAST
# =========================================================

@bot.message_handler(
    func=lambda m: m.text == "📃Xabar yuborish"
)
def start_broadcast(message):

    if not is_admin(message.from_user.id):
        return

    admin_id = message.from_user.id

    broadcast_mode.add(admin_id)

    bot.send_message(
        message.chat.id,
        "❇️ Yuboriladigan xabarni yuboring.\n\n"
        "Matn, rasm, video, audio, hujjat yoki stiker "
        "yuborishingiz mumkin.\n\n"
        "Bekor qilish uchun /cancel yuboring."
    )


@bot.message_handler(commands=["cancel"])
def cancel_command(message):

    admin_id = message.from_user.id

    if not is_admin(admin_id):
        return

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

    admin_id = message.from_user.id

    users = get_all_users()

    success = 0
    failed = 0

    bot.send_message(
        message.chat.id,
        f"⏳ Xabar {len(users)} ta foydalanuvchiga yuborilmoqda..."
    )

    for user_id in users:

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
                "Broadcast failed for user %s: %s",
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
# 13. ADMIN REPLY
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

    if not is_registered(user_id):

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

        logger.error(
            "Admin reply failed for user %s: %s",
            user_id,
            e
        )

        bot.send_message(
            message.chat.id,
            "❌ Xabar yuborilmadi. "
            "Foydalanuvchi botni bloklagan bo'lishi mumkin."
        )

    return True


# =========================================================
# 14. MAIN MESSAGE HANDLER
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
        "video_note",
        "contact",
        "location",
        "venue",
        "dice",
        "poll"
    ]
)
def handle_messages(message):

    user = message.from_user

    user_id = user.id

    # Register or update user
    register_user(user)

    # -----------------------------------------------------
    # ADMIN MESSAGES
    # -----------------------------------------------------

    if is_admin(user_id):

        # Broadcast mode
        if user_id in broadcast_mode:

            broadcast_message(message)

            return

        # Reply to user
        if admin_reply(message):
            return

        # Other admin messages
        if message.content_type == "text":

            bot.send_message(
                message.chat.id,
                "Admin panelidan foydalaning.\n\n"
                "Foydalanuvchiga javob berish uchun:\n\n"
                "USER_ID\n"
                "Your message"
            )

        return

    # -----------------------------------------------------
    # NORMAL USER MESSAGES
    # -----------------------------------------------------

    # Check whether bot is active
    if not get_bot_status():

        bot.send_message(
            message.chat.id,
            "⛔️ Hozirda natijalarni qabul qilish to'xtatilgan."
        )

        return

    username = (
        f"@{user.username}"
        if user.username
        else "Username mavjud emas"
    )

    # Send user information and message to admins
    for admin_id in get_admin_ids():

        try:

            bot.send_message(
                admin_id,
                "📩 Yangi xabar!\n\n"
                f"👤 Ism: {user.first_name}\n"
                f"🔗 Username: {username}\n"
                f"🆔 User ID: {user_id}"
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
# 15. BOT STARTUP
# =========================================================

if __name__ == "__main__":

    try:

        # Initialize PostgreSQL
        init_database()

        # Test database
        print("PostgreSQL connected successfully!")
        print("Registered users:", get_user_count())

        # Register Telegram commands
        bot.set_my_commands([
            types.BotCommand("start", "Botni ishga tushirish"),
            types.BotCommand("help", "Yordam va aloqa"),
            types.BotCommand("join", "Bizning kanalimiz")
        ])

        print("Your bot is running...")

        bot.infinity_polling(
            skip_pending=True,
            timeout=30,
            long_polling_timeout=25
        )

    except Exception:

        logger.exception("Bot stopped because of an error.")

        raise
