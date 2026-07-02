# -*- coding: utf-8 -*-
"""
Token Based Telegram Bot Builder

کارکرد:
- کاربر قالب ربات را انتخاب می‌کند.
- اگر امتیاز کافی داشته باشد، ربات‌ساز از کاربر توکن ربات می‌خواهد.
- کاربر در BotFather یک ربات می‌سازد و توکن را می‌فرستد.
- این کد توکن را بررسی می‌کند.
- همان ربات را خودکار به قالب انتخاب‌شده تبدیل می‌کند.
- آیدی و یوزرنیم ربات ساخته‌شده برای کاربر ارسال می‌شود.
- کاربر داخل ربات خودش با دستور /admin پنل مدیریت دارد.

نصب:
pip install -r requirements.txt

اجرا:
python bot.py
"""

import asyncio
import json
import random
import sqlite3
import string
from datetime import datetime

import aiohttp


# ===================== تنظیمات اصلی =====================

BUILDER_BOT_TOKEN = "8954722038:AAEnMgBh8fcVBETUneE7DVq5cE2wlNZkLik"

# برای گرفتن آیدی عددی خودت، اول ربات‌ساز را اجرا کن و داخلش بزن /myid
ADMIN_IDS = [7619019248]

SUPPORT_USERNAME = "D4RKDRAGUN"

FORCE_CHANNEL_USERNAME = "@Hack_R4ei30"
FORCE_CHANNEL_LINK = "https://t.me/Hack_R4ei30"

REFERRAL_REWARD = 2
DB_NAME = "bot_builder_tokens.db"


# ===================== دیتابیس =====================

conn = sqlite3.connect(DB_NAME, check_same_thread=False)
cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    points INTEGER DEFAULT 0,
    ref_by INTEGER,
    state TEXT,
    state_data TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS child_bots (
    bot_user_id INTEGER PRIMARY KEY,
    owner_id INTEGER,
    token TEXT,
    username TEXT,
    first_name TEXT,
    template_id INTEGER,
    template_name TEXT,
    template_type TEXT,
    welcome_text TEXT,
    active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS child_users (
    bot_user_id INTEGER,
    user_id INTEGER,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (bot_user_id, user_id)
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS child_products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bot_user_id INTEGER,
    name TEXT,
    price TEXT,
    description TEXT,
    active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS child_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bot_user_id INTEGER,
    customer_id INTEGER,
    product_id INTEGER,
    product_name TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS child_states (
    bot_user_id INTEGER,
    user_id INTEGER,
    state TEXT,
    data TEXT,
    PRIMARY KEY (bot_user_id, user_id)
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS child_offsets (
    bot_user_id INTEGER PRIMARY KEY,
    offset INTEGER DEFAULT 0
)
""")

conn.commit()


# ===================== قالب‌ها =====================

BOT_TYPES = [
    "خدمات مجازی",
    "سنگ کاغذ قیچی",
    "فروشگاهی",
    "ثبت سفارش",
    "پشتیبانی آنلاین",
    "دانلودر ساده",
    "مسابقه",
    "فال و سرگرمی",
    "آموزشی",
    "نوبت‌دهی",
    "مدیریت کانال",
    "ارسال ناشناس",
    "دریافت شماره",
    "عضویت ویژه",
    "آزمون",
    "موزیک",
    "لینک‌ساز",
    "پیام‌رسان",
    "تبلیغات",
    "قرعه‌کشی",
]

TYPE_COST = {
    "خدمات مجازی": 5,
    "سنگ کاغذ قیچی": 3,
    "فروشگاهی": 7,
    "ثبت سفارش": 6,
    "پشتیبانی آنلاین": 5,
    "دانلودر ساده": 4,
    "مسابقه": 5,
    "فال و سرگرمی": 3,
    "آموزشی": 5,
    "نوبت‌دهی": 6,
    "مدیریت کانال": 8,
    "ارسال ناشناس": 6,
    "دریافت شماره": 5,
    "عضویت ویژه": 7,
    "آزمون": 6,
    "موزیک": 5,
    "لینک‌ساز": 4,
    "پیام‌رسان": 6,
    "تبلیغات": 5,
    "قرعه‌کشی": 5,
}

TEMPLATES = {}
for i in range(1, 301):
    t = BOT_TYPES[(i - 1) % len(BOT_TYPES)]
    TEMPLATES[i] = {
        "name": f"قالب {i} - {t}",
        "type": t,
        "cost": TYPE_COST.get(t, 5),
        "description": f"ربات آماده {t}؛ بعد از دریافت توکن، خودکار روی ربات کاربر فعال می‌شود."
    }


# ===================== ابزار API تلگرام =====================

API_URL = "https://api.telegram.org/bot{token}/{method}"


async def api_call(session, token, method, data=None, timeout=35):
    url = API_URL.format(token=token, method=method)
    try:
        async with session.post(url, json=data or {}, timeout=timeout) as resp:
            return await resp.json()
    except Exception as e:
        return {"ok": False, "description": str(e)}


async def send_message(session, token, chat_id, text, reply_markup=None):
    data = {
        "chat_id": chat_id,
        "text": text,
        "disable_web_page_preview": True
    }
    if reply_markup:
        data["reply_markup"] = reply_markup
    return await api_call(session, token, "sendMessage", data)


async def edit_message(session, token, chat_id, message_id, text, reply_markup=None):
    data = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "disable_web_page_preview": True
    }
    if reply_markup:
        data["reply_markup"] = reply_markup
    return await api_call(session, token, "editMessageText", data)


async def answer_callback(session, token, callback_id, text=None, alert=False):
    data = {
        "callback_query_id": callback_id,
        "show_alert": alert
    }
    if text:
        data["text"] = text
    return await api_call(session, token, "answerCallbackQuery", data)


async def get_me(session, token):
    res = await api_call(session, token, "getMe")
    if res.get("ok"):
        return res.get("result")
    return None


async def delete_webhook(session, token):
    return await api_call(session, token, "deleteWebhook", {"drop_pending_updates": True})


async def set_my_commands(session, token, commands):
    return await api_call(session, token, "setMyCommands", {"commands": commands})


# ===================== ابزار دیتابیس =====================

def get_setting(key, default="0"):
    cur.execute("SELECT value FROM settings WHERE key=?", (key,))
    row = cur.fetchone()
    return row[0] if row else default


def set_setting(key, value):
    cur.execute("INSERT OR REPLACE INTO settings(key, value) VALUES(?, ?)", (key, str(value)))
    conn.commit()


def is_admin(user_id):
    return user_id in ADMIN_IDS


def add_user(user_id, ref_by=None):
    cur.execute("SELECT user_id FROM users WHERE user_id=?", (user_id,))
    if cur.fetchone():
        return False

    if ref_by == user_id:
        ref_by = None

    cur.execute(
        "INSERT INTO users(user_id, points, ref_by) VALUES(?, ?, ?)",
        (user_id, 0, ref_by)
    )
    conn.commit()

    if ref_by:
        cur.execute("SELECT user_id FROM users WHERE user_id=?", (ref_by,))
        if cur.fetchone():
            cur.execute("UPDATE users SET points = points + ? WHERE user_id=?", (REFERRAL_REWARD, ref_by))
            conn.commit()

    return True


def get_points(user_id):
    cur.execute("SELECT points FROM users WHERE user_id=?", (user_id,))
    row = cur.fetchone()
    return int(row[0]) if row else 0


def change_points(user_id, amount):
    add_user(user_id)
    cur.execute("UPDATE users SET points = points + ? WHERE user_id=?", (amount, user_id))
    conn.commit()


def set_points(user_id, points):
    add_user(user_id)
    cur.execute("UPDATE users SET points=? WHERE user_id=?", (points, user_id))
    conn.commit()


def set_user_state(user_id, state=None, data=None):
    cur.execute(
        "UPDATE users SET state=?, state_data=? WHERE user_id=?",
        (state, json.dumps(data or {}, ensure_ascii=False), user_id)
    )
    conn.commit()


def get_user_state(user_id):
    cur.execute("SELECT state, state_data FROM users WHERE user_id=?", (user_id,))
    row = cur.fetchone()
    if not row:
        return None, {}
    state = row[0]
    try:
        data = json.loads(row[1] or "{}")
    except Exception:
        data = {}
    return state, data


def save_child_bot(bot_info, token, owner_id, template_id):
    template = TEMPLATES[template_id]
    bot_user_id = bot_info["id"]
    username = bot_info.get("username", "")
    first_name = bot_info.get("first_name", "")

    welcome = f"سلام 👋\nبه {template['name']} خوش آمدید."

    cur.execute("""
        INSERT OR REPLACE INTO child_bots(
            bot_user_id, owner_id, token, username, first_name,
            template_id, template_name, template_type, welcome_text, active
        )
        VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
    """, (
        bot_user_id,
        owner_id,
        token,
        username,
        first_name,
        template_id,
        template["name"],
        template["type"],
        welcome
    ))
    cur.execute("INSERT OR IGNORE INTO child_offsets(bot_user_id, offset) VALUES(?, 0)", (bot_user_id,))
    conn.commit()


def get_child_bot(bot_user_id):
    cur.execute("""
        SELECT bot_user_id, owner_id, token, username, first_name,
               template_id, template_name, template_type, welcome_text, active
        FROM child_bots
        WHERE bot_user_id=?
    """, (bot_user_id,))
    return cur.fetchone()


def get_child_bots(owner_id=None, active_only=False):
    if owner_id:
        if active_only:
            cur.execute("""
                SELECT bot_user_id, owner_id, token, username, first_name,
                       template_id, template_name, template_type, welcome_text, active
                FROM child_bots
                WHERE owner_id=? AND active=1
                ORDER BY created_at DESC
            """, (owner_id,))
        else:
            cur.execute("""
                SELECT bot_user_id, owner_id, token, username, first_name,
                       template_id, template_name, template_type, welcome_text, active
                FROM child_bots
                WHERE owner_id=?
                ORDER BY created_at DESC
            """, (owner_id,))
    else:
        if active_only:
            cur.execute("""
                SELECT bot_user_id, owner_id, token, username, first_name,
                       template_id, template_name, template_type, welcome_text, active
                FROM child_bots
                WHERE active=1
                ORDER BY created_at DESC
            """)
        else:
            cur.execute("""
                SELECT bot_user_id, owner_id, token, username, first_name,
                       template_id, template_name, template_type, welcome_text, active
                FROM child_bots
                ORDER BY created_at DESC
            """)
    return cur.fetchall()


def register_child_user(bot_user_id, user_id):
    cur.execute(
        "INSERT OR IGNORE INTO child_users(bot_user_id, user_id) VALUES(?, ?)",
        (bot_user_id, user_id)
    )
    conn.commit()


def set_child_state(bot_user_id, user_id, state=None, data=None):
    if state is None:
        cur.execute("DELETE FROM child_states WHERE bot_user_id=? AND user_id=?", (bot_user_id, user_id))
    else:
        cur.execute("""
            INSERT OR REPLACE INTO child_states(bot_user_id, user_id, state, data)
            VALUES(?, ?, ?, ?)
        """, (bot_user_id, user_id, state, json.dumps(data or {}, ensure_ascii=False)))
    conn.commit()


def get_child_state(bot_user_id, user_id):
    cur.execute("SELECT state, data FROM child_states WHERE bot_user_id=? AND user_id=?", (bot_user_id, user_id))
    row = cur.fetchone()
    if not row:
        return None, {}
    try:
        data = json.loads(row[1] or "{}")
    except Exception:
        data = {}
    return row[0], data


def update_child_welcome(bot_user_id, text):
    cur.execute("UPDATE child_bots SET welcome_text=? WHERE bot_user_id=?", (text, bot_user_id))
    conn.commit()


def set_child_active(bot_user_id, active):
    cur.execute("UPDATE child_bots SET active=? WHERE bot_user_id=?", (active, bot_user_id))
    conn.commit()


def get_child_offset(bot_user_id):
    cur.execute("SELECT offset FROM child_offsets WHERE bot_user_id=?", (bot_user_id,))
    row = cur.fetchone()
    return int(row[0]) if row else 0


def set_child_offset(bot_user_id, offset):
    cur.execute("INSERT OR REPLACE INTO child_offsets(bot_user_id, offset) VALUES(?, ?)", (bot_user_id, offset))
    conn.commit()


# ===================== کیبوردها =====================

def kb(rows):
    return {"inline_keyboard": rows}


def b(text, callback_data=None, url=None):
    item = {"text": text}
    if callback_data:
        item["callback_data"] = callback_data
    if url:
        item["url"] = url
    return item


def join_keyboard():
    return kb([
        [b("عضویت در کانال", url=FORCE_CHANNEL_LINK)],
        [b("عضو شدم ✅", callback_data="check_join")]
    ])


def main_keyboard():
    return kb([
        [b("ساخت ربات 🤖", callback_data="templates_1")],
        [b("ربات‌های من ⚙️", callback_data="my_bots")],
        [b("امتیاز من 💰", callback_data="points")],
        [b("لینک دعوت من 🔗", callback_data="referral")],
        [b("خرید امتیاز 💳", url=f"https://t.me/{SUPPORT_USERNAME}")]
    ])


def admin_keyboard():
    return kb([
        [b("آمار ربات‌ساز 📊", callback_data="admin_stats")],
        [b("ربات‌های ساخته‌شده 🤖", callback_data="admin_childs")],
        [b("راهنمای امتیاز ➕", callback_data="admin_points_help")],
        [b("راهنمای پیام همگانی 📣", callback_data="admin_broadcast_help")],
        [b("بازگشت 🔙", callback_data="back_home")]
    ])


def templates_keyboard(page):
    per_page = 10
    start_id = (page - 1) * per_page + 1
    end_id = min(start_id + per_page - 1, 300)

    rows = []
    for tid in range(start_id, end_id + 1):
        t = TEMPLATES[tid]
        rows.append([b(f"{t['name']} | {t['cost']} امتیاز", callback_data=f"template_{tid}")])

    nav = []
    if page > 1:
        nav.append(b("قبلی ⬅️", callback_data=f"templates_{page-1}"))
    if end_id < 300:
        nav.append(b("بعدی ➡️", callback_data=f"templates_{page+1}"))
    if nav:
        rows.append(nav)

    rows.append([b("بازگشت 🔙", callback_data="back_home")])
    return kb(rows)


def child_admin_keyboard(bot_user_id, template_type):
    rows = [
        [b("تغییر متن شروع ✏️", callback_data="ca_welcome")],
        [b("ارسال پیام همگانی 📣", callback_data="ca_broadcast")],
    ]

    if template_type in ["فروشگاهی", "خدمات مجازی", "ثبت سفارش"]:
        rows.append([b("افزودن محصول/خدمت ➕", callback_data="ca_add_product")])
        rows.append([b("لیست محصولات/خدمات 🛒", callback_data="ca_products")])

    rows.append([b("روشن/خاموش کردن ربات 🔌", callback_data="ca_toggle")])
    rows.append([b("بازگشت 🔙", callback_data="ca_back")])
    return kb(rows)


def child_start_keyboard(bot_user_id, template_type, is_owner=False):
    rows = []

    if template_type in ["فروشگاهی", "خدمات مجازی", "ثبت سفارش"]:
        rows.append([b("مشاهده محصولات/خدمات 🛒", callback_data="cu_products")])

    if template_type == "سنگ کاغذ قیچی":
        rows.append([
            b("سنگ 🪨", callback_data="rps_سنگ"),
            b("کاغذ 📄", callback_data="rps_کاغذ"),
            b("قیچی ✂️", callback_data="rps_قیچی")
        ])

    rows.append([b("پشتیبانی 👨‍💻", callback_data="cu_support")])

    if is_owner:
        rows.append([b("پنل مدیریت ⚙️", callback_data="ca_panel")])

    return kb(rows)


# ===================== جوین اجباری ربات‌ساز =====================

async def is_joined(session, user_id):
    res = await api_call(session, BUILDER_BOT_TOKEN, "getChatMember", {
        "chat_id": FORCE_CHANNEL_USERNAME,
        "user_id": user_id
    })
    if not res.get("ok"):
        return False
    status = res["result"].get("status")
    return status in ["member", "administrator", "creator"]


async def show_force_join(session, chat_id):
    await send_message(
        session,
        BUILDER_BOT_TOKEN,
        chat_id,
        "برای استفاده از ربات‌ساز ابتدا باید عضو کانال زیر شوید.\nبعد از عضویت روی «عضو شدم» بزنید.",
        join_keyboard()
    )


async def show_main_menu(session, user_id):
    me = await get_me(session, BUILDER_BOT_TOKEN)
    username = me.get("username", "YourBot") if me else "YourBot"
    points = get_points(user_id)
    ref_link = f"https://t.me/{username}?start={user_id}"

    text = f"""
سلام 👋
به ربات‌ساز خوش آمدید.

امتیاز شما:
{points}

با دعوت هر زیرمجموعه، {REFERRAL_REWARD} امتیاز می‌گیرید.

لینک دعوت شما:
{ref_link}
"""
    await send_message(session, BUILDER_BOT_TOKEN, user_id, text, main_keyboard())


# ===================== هندلر ربات‌ساز اصلی =====================

async def handle_builder_message(session, message):
    chat = message.get("chat", {})
    user = message.get("from", {})
    user_id = user.get("id")
    chat_id = chat.get("id")
    text = message.get("text", "")

    if not user_id or not chat_id:
        return

    if text.startswith("/start"):
        parts = text.split(maxsplit=1)
        ref_by = None
        if len(parts) > 1:
            try:
                ref_by = int(parts[1])
            except Exception:
                ref_by = None

        add_user(user_id, ref_by)

        if not await is_joined(session, user_id):
            await show_force_join(session, chat_id)
            return

        await show_main_menu(session, user_id)
        return

    add_user(user_id)

    if text.startswith("/myid"):
        await send_message(
            session,
            BUILDER_BOT_TOKEN,
            chat_id,
            f"آیدی عددی شما:\n\n{user_id}\n\nبرای مدیر شدن داخل فایل bot.py این قسمت را تغییر بده:\nADMIN_IDS = [{user_id}]"
        )
        return

    if text.startswith("/admin"):
        if not is_admin(user_id):
            await send_message(session, BUILDER_BOT_TOKEN, chat_id, "شما مدیر ربات‌ساز نیستید.")
            return
        await send_message(session, BUILDER_BOT_TOKEN, chat_id, "پنل مدیریت ربات‌ساز:", admin_keyboard())
        return

    if text.startswith("/addpoints"):
        if not is_admin(user_id):
            return
        parts = text.split()
        if len(parts) != 3:
            await send_message(session, BUILDER_BOT_TOKEN, chat_id, "فرمت درست:\n/addpoints USER_ID AMOUNT")
            return
        try:
            target = int(parts[1])
            amount = int(parts[2])
        except Exception:
            await send_message(session, BUILDER_BOT_TOKEN, chat_id, "آیدی و امتیاز باید عدد باشند.")
            return
        change_points(target, amount)
        await send_message(session, BUILDER_BOT_TOKEN, chat_id, f"انجام شد ✅\nامتیاز فعلی کاربر: {get_points(target)}")
        return

    if text.startswith("/setpoints"):
        if not is_admin(user_id):
            return
        parts = text.split()
        if len(parts) != 3:
            await send_message(session, BUILDER_BOT_TOKEN, chat_id, "فرمت درست:\n/setpoints USER_ID POINTS")
            return
        try:
            target = int(parts[1])
            points = int(parts[2])
        except Exception:
            await send_message(session, BUILDER_BOT_TOKEN, chat_id, "آیدی و امتیاز باید عدد باشند.")
            return
        set_points(target, points)
        await send_message(session, BUILDER_BOT_TOKEN, chat_id, "انجام شد ✅")
        return

    if text.startswith("/broadcast"):
        if not is_admin(user_id):
            return
        msg = text.replace("/broadcast", "", 1).strip()
        if not msg:
            await send_message(session, BUILDER_BOT_TOKEN, chat_id, "فرمت درست:\n/broadcast متن پیام")
            return
        cur.execute("SELECT user_id FROM users")
        rows = cur.fetchall()
        sent = 0
        failed = 0
        for (uid,) in rows:
            r = await send_message(session, BUILDER_BOT_TOKEN, uid, msg)
            if r.get("ok"):
                sent += 1
            else:
                failed += 1
        await send_message(session, BUILDER_BOT_TOKEN, chat_id, f"ارسال تمام شد ✅\nموفق: {sent}\nناموفق: {failed}")
        return

    state, data = get_user_state(user_id)

    if state == "awaiting_child_token":
        await process_child_token(session, user_id, chat_id, text, data)
        return

    await send_message(session, BUILDER_BOT_TOKEN, chat_id, "از منوی زیر استفاده کن:", main_keyboard())


async def process_child_token(session, user_id, chat_id, token_text, state_data):
    token = token_text.strip()
    template_id = int(state_data.get("template_id", 0))

    if template_id not in TEMPLATES:
        set_user_state(user_id, None)
        await send_message(session, BUILDER_BOT_TOKEN, chat_id, "قالب انتخابی پیدا نشد. دوباره از اول امتحان کن.")
        return

    template = TEMPLATES[template_id]
    cost = template["cost"]

    if get_points(user_id) < cost:
        set_user_state(user_id, None)
        await send_message(session, BUILDER_BOT_TOKEN, chat_id, "امتیاز شما کافی نیست.", main_keyboard())
        return

    if ":" not in token or len(token) < 30:
        await send_message(session, BUILDER_BOT_TOKEN, chat_id, "این توکن معتبر به نظر نمی‌رسد. توکن را دقیقاً از BotFather کپی کن و بفرست.")
        return

    bot_info = await get_me(session, token)

    if not bot_info or not bot_info.get("is_bot"):
        await send_message(session, BUILDER_BOT_TOKEN, chat_id, "توکن اشتباه است یا ربات قابل دسترسی نیست. دوباره توکن صحیح را بفرست.")
        return

    bot_user_id = bot_info["id"]
    username = bot_info.get("username", "")

    cur.execute("SELECT owner_id FROM child_bots WHERE bot_user_id=?", (bot_user_id,))
    old = cur.fetchone()
    if old and int(old[0]) != user_id:
        await send_message(session, BUILDER_BOT_TOKEN, chat_id, "این ربات قبلاً برای کاربر دیگری ثبت شده است.")
        return

    await delete_webhook(session, token)

    await set_my_commands(session, token, [
        {"command": "start", "description": "شروع ربات"},
        {"command": "admin", "description": "پنل مدیریت"}
    ])

    save_child_bot(bot_info, token, user_id, template_id)
    change_points(user_id, -cost)
    set_user_state(user_id, None)

    await send_message(
        session,
        BUILDER_BOT_TOKEN,
        chat_id,
        f"""
ربات شما با موفقیت ساخته و فعال شد ✅

قالب:
{template['name']}

امتیاز کسر شده:
{cost}

آیدی عددی ربات:
{bot_user_id}

یوزرنیم ربات:
@{username}

لینک ربات:
https://t.me/{username}

برای مدیریت ربات خودت، وارد رباتت شو و بزن:
/admin
"""
    )

    for admin_id in ADMIN_IDS:
        await send_message(
            session,
            BUILDER_BOT_TOKEN,
            admin_id,
            f"ربات جدید ساخته شد ✅\n\nمالک: {user_id}\nربات: @{username}\nقالب: {template['name']}"
        )

    await start_child_task(session, bot_user_id)


async def handle_builder_callback(session, callback):
    callback_id = callback.get("id")
    data = callback.get("data", "")
    msg = callback.get("message", {})
    chat_id = msg.get("chat", {}).get("id")
    message_id = msg.get("message_id")
    user = callback.get("from", {})
    user_id = user.get("id")

    await answer_callback(session, BUILDER_BOT_TOKEN, callback_id)

    if not user_id or not chat_id:
        return

    add_user(user_id)

    if data == "check_join":
        if await is_joined(session, user_id):
            await edit_message(session, BUILDER_BOT_TOKEN, chat_id, message_id, "عضویت تایید شد ✅")
            await show_main_menu(session, user_id)
        else:
            await edit_message(
                session,
                BUILDER_BOT_TOKEN,
                chat_id,
                message_id,
                "هنوز عضو کانال نشده‌اید.",
                join_keyboard()
            )
        return

    if not await is_joined(session, user_id):
        await edit_message(
            session,
            BUILDER_BOT_TOKEN,
            chat_id,
            message_id,
            "برای استفاده از ربات‌ساز ابتدا عضو کانال شوید.",
            join_keyboard()
        )
        return

    if data == "back_home":
        await edit_message(session, BUILDER_BOT_TOKEN, chat_id, message_id, "منوی اصلی:", main_keyboard())
        return

    if data == "points":
        await edit_message(
            session,
            BUILDER_BOT_TOKEN,
            chat_id,
            message_id,
            f"امتیاز فعلی شما:\n{get_points(user_id)}",
            kb([[b("خرید امتیاز 💳", url=f"https://t.me/{SUPPORT_USERNAME}")], [b("بازگشت 🔙", callback_data="back_home")]])
        )
        return

    if data == "referral":
        me = await get_me(session, BUILDER_BOT_TOKEN)
        username = me.get("username", "YourBot") if me else "YourBot"
        ref_link = f"https://t.me/{username}?start={user_id}"
        await edit_message(
            session,
            BUILDER_BOT_TOKEN,
            chat_id,
            message_id,
            f"لینک دعوت شما:\n\n{ref_link}\n\nبا هر زیرمجموعه {REFERRAL_REWARD} امتیاز می‌گیری.",
            kb([[b("بازگشت 🔙", callback_data="back_home")]])
        )
        return

    if data == "my_bots":
        bots = get_child_bots(owner_id=user_id)
        if not bots:
            await edit_message(
                session,
                BUILDER_BOT_TOKEN,
                chat_id,
                message_id,
                "شما هنوز رباتی نساخته‌اید.",
                kb([[b("ساخت ربات 🤖", callback_data="templates_1")], [b("بازگشت 🔙", callback_data="back_home")]])
            )
            return

        text = "ربات‌های شما ⚙️\n\n"
        rows = []
        for bot in bots[:20]:
            bot_user_id, owner_id, token, username, first_name, tid, tname, ttype, welcome, active = bot
            status = "روشن" if active else "خاموش"
            text += f"@{username}\nقالب: {tname}\nوضعیت: {status}\n\n"
            rows.append([b(f"ورود به @{username}", url=f"https://t.me/{username}")])

        rows.append([b("بازگشت 🔙", callback_data="back_home")])
        await edit_message(session, BUILDER_BOT_TOKEN, chat_id, message_id, text, kb(rows))
        return

    if data.startswith("templates_"):
        page = int(data.split("_")[1])
        await edit_message(
            session,
            BUILDER_BOT_TOKEN,
            chat_id,
            message_id,
            f"لیست قالب‌ها\nصفحه {page} از 30",
            templates_keyboard(page)
        )
        return

    if data.startswith("template_"):
        tid = int(data.split("_")[1])
        t = TEMPLATES.get(tid)
        if not t:
            return
        await edit_message(
            session,
            BUILDER_BOT_TOKEN,
            chat_id,
            message_id,
            f"""
{t['name']}

نوع:
{t['type']}

توضیح:
{t['description']}

هزینه:
{t['cost']} امتیاز

بعد از خرید، از شما توکن ربات گرفته می‌شود و همان ربات خودکار به این قالب تبدیل می‌شود.
""",
            kb([
                [b("خرید و ارسال توکن ✅", callback_data=f"buy_{tid}")],
                [b("بازگشت 🔙", callback_data="templates_1")]
            ])
        )
        return

    if data.startswith("buy_"):
        tid = int(data.split("_")[1])
        t = TEMPLATES.get(tid)
        if not t:
            return

        if get_points(user_id) < t["cost"]:
            await edit_message(
                session,
                BUILDER_BOT_TOKEN,
                chat_id,
                message_id,
                f"""
امتیاز شما کافی نیست.

قالب:
{t['name']}

هزینه:
{t['cost']} امتیاز

امتیاز شما:
{get_points(user_id)}

برای خرید امتیاز به پشتیبانی پیام دهید:
@{SUPPORT_USERNAME}
""",
                kb([[b("خرید امتیاز 💳", url=f"https://t.me/{SUPPORT_USERNAME}")], [b("بازگشت 🔙", callback_data="back_home")]])
            )
            return

        set_user_state(user_id, "awaiting_child_token", {"template_id": tid})
        await edit_message(
            session,
            BUILDER_BOT_TOKEN,
            chat_id,
            message_id,
            f"""
قالب انتخاب شد ✅

قالب:
{t['name']}

هزینه:
{t['cost']} امتیاز

حالا برو داخل BotFather یک ربات بساز و توکن آن ربات را همینجا ارسال کن.

بعد از ارسال توکن:
- امتیاز از حساب شما کم می‌شود.
- ربات شما خودکار به قالب {t['type']} تبدیل می‌شود.
- خودتان مدیر ربات می‌شوید.
- داخل ربات خودتان با /admin پنل مدیریت دارید.

برای لغو، /start را بزن.
"""
        )
        return

    if data.startswith("admin_"):
        if not is_admin(user_id):
            await edit_message(session, BUILDER_BOT_TOKEN, chat_id, message_id, "شما مدیر ربات‌ساز نیستید.")
            return

        if data == "admin_stats":
            cur.execute("SELECT COUNT(*) FROM users")
            users_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM child_bots")
            bots_count = cur.fetchone()[0]
            cur.execute("SELECT COALESCE(SUM(points),0) FROM users")
            all_points = cur.fetchone()[0]
            await edit_message(
                session,
                BUILDER_BOT_TOKEN,
                chat_id,
                message_id,
                f"آمار 📊\n\nکاربران: {users_count}\nربات‌های ساخته‌شده: {bots_count}\nمجموع امتیاز کاربران: {all_points}",
                admin_keyboard()
            )
            return

        if data == "admin_childs":
            bots = get_child_bots()
            text = "آخرین ربات‌های ساخته‌شده 🤖\n\n"
            for bot in bots[:15]:
                bot_user_id, owner_id, token, username, first_name, tid, tname, ttype, welcome, active = bot
                text += f"@{username}\nمالک: {owner_id}\nقالب: {tname}\n\n"
            if len(text) < 40:
                text = "هنوز رباتی ساخته نشده است."
            await edit_message(session, BUILDER_BOT_TOKEN, chat_id, message_id, text, admin_keyboard())
            return

        if data == "admin_points_help":
            await edit_message(
                session,
                BUILDER_BOT_TOKEN,
                chat_id,
                message_id,
                "دستورات امتیاز:\n\n/addpoints USER_ID AMOUNT\n/setpoints USER_ID POINTS",
                admin_keyboard()
            )
            return

        if data == "admin_broadcast_help":
            await edit_message(
                session,
                BUILDER_BOT_TOKEN,
                chat_id,
                message_id,
                "ارسال پیام همگانی:\n\n/broadcast متن پیام",
                admin_keyboard()
            )
            return


async def builder_poller(session):
    await delete_webhook(session, BUILDER_BOT_TOKEN)

    while True:
        try:
            offset = int(get_setting("builder_offset", "0"))
            res = await api_call(session, BUILDER_BOT_TOKEN, "getUpdates", {
                "offset": offset,
                "timeout": 25,
                "allowed_updates": ["message", "callback_query"]
            }, timeout=35)

            if not res.get("ok"):
                await asyncio.sleep(3)
                continue

            for upd in res.get("result", []):
                set_setting("builder_offset", upd["update_id"] + 1)

                if "message" in upd:
                    await handle_builder_message(session, upd["message"])
                elif "callback_query" in upd:
                    await handle_builder_callback(session, upd["callback_query"])

        except Exception as e:
            print("builder_poller error:", e)
            await asyncio.sleep(3)


# ===================== ربات‌های ساخته‌شده کاربران =====================

child_tasks = {}


async def send_child_home(session, child, chat_id, user_id):
    bot_user_id, owner_id, token, username, first_name, tid, tname, ttype, welcome, active = child

    is_owner_user = int(user_id) == int(owner_id)

    if not active and not is_owner_user:
        await send_message(session, token, chat_id, "این ربات فعلاً غیرفعال است.")
        return

    await send_message(
        session,
        token,
        chat_id,
        welcome,
        child_start_keyboard(bot_user_id, ttype, is_owner_user)
    )


async def handle_child_message(session, child, message):
    bot_user_id, owner_id, token, username, first_name, tid, tname, ttype, welcome, active = child

    chat = message.get("chat", {})
    user = message.get("from", {})
    chat_id = chat.get("id")
    user_id = user.get("id")
    text = message.get("text", "")

    if not chat_id or not user_id:
        return

    register_child_user(bot_user_id, user_id)

    owner = int(user_id) == int(owner_id)

    state, sdata = get_child_state(bot_user_id, user_id)

    if owner and state == "wait_welcome":
        update_child_welcome(bot_user_id, text)
        set_child_state(bot_user_id, user_id, None)
        await send_message(session, token, chat_id, "متن شروع با موفقیت تغییر کرد ✅")
        return

    if owner and state == "wait_product":
        parts = [p.strip() for p in text.split("|")]
        if len(parts) < 2:
            await send_message(
                session,
                token,
                chat_id,
                "فرمت اشتباه است.\n\nفرمت درست:\nنام محصول | قیمت | توضیحات"
            )
            return

        name = parts[0]
        price = parts[1]
        desc = parts[2] if len(parts) >= 3 else ""

        cur.execute("""
            INSERT INTO child_products(bot_user_id, name, price, description)
            VALUES(?, ?, ?, ?)
        """, (bot_user_id, name, price, desc))
        conn.commit()

        set_child_state(bot_user_id, user_id, None)
        await send_message(session, token, chat_id, "محصول/خدمت با موفقیت اضافه شد ✅")
        return

    if owner and state == "wait_broadcast":
        cur.execute("SELECT user_id FROM child_users WHERE bot_user_id=?", (bot_user_id,))
        rows = cur.fetchall()
        sent = 0
        failed = 0
        for (uid,) in rows:
            if int(uid) == int(owner_id):
                continue
            res = await send_message(session, token, uid, text)
            if res.get("ok"):
                sent += 1
            else:
                failed += 1

        set_child_state(bot_user_id, user_id, None)
        await send_message(session, token, chat_id, f"ارسال تمام شد ✅\nموفق: {sent}\nناموفق: {failed}")
        return

    if text.startswith("/start"):
        await send_child_home(session, child, chat_id, user_id)
        return

    if text.startswith("/admin"):
        if not owner:
            await send_message(session, token, chat_id, "شما مدیر این ربات نیستید.")
            return
        await send_message(session, token, chat_id, "پنل مدیریت ربات شما:", child_admin_keyboard(bot_user_id, ttype))
        return

    if not active and not owner:
        await send_message(session, token, chat_id, "این ربات فعلاً غیرفعال است.")
        return

    if ttype == "سنگ کاغذ قیچی":
        await send_message(
            session,
            token,
            chat_id,
            "یکی را انتخاب کن:",
            child_start_keyboard(bot_user_id, ttype, owner)
        )
        return

    if ttype in ["فروشگاهی", "خدمات مجازی", "ثبت سفارش"]:
        await show_child_products(session, child, chat_id, owner)
        return

    await send_child_home(session, child, chat_id, user_id)


async def show_child_products(session, child, chat_id, is_owner=False):
    bot_user_id, owner_id, token, username, first_name, tid, tname, ttype, welcome, active = child

    cur.execute("""
        SELECT id, name, price, description
        FROM child_products
        WHERE bot_user_id=? AND active=1
        ORDER BY id DESC
        LIMIT 30
    """, (bot_user_id,))
    products = cur.fetchall()

    if not products:
        msg = "هنوز محصول/خدمتی ثبت نشده است."
        if is_owner:
            msg += "\n\nبرای افزودن محصول از /admin استفاده کن."
        await send_message(session, token, chat_id, msg, child_start_keyboard(bot_user_id, ttype, is_owner))
        return

    rows = []
    text = "محصولات/خدمات 🛒\n\n"
    for pid, name, price, desc in products:
        text += f"{name}\nقیمت: {price}\n"
        if desc:
            text += f"{desc}\n"
        text += "\n"
        rows.append([b(f"سفارش {name}", callback_data=f"cu_order_{pid}")])

    rows.append([b("بازگشت 🔙", callback_data="cu_home")])
    await send_message(session, token, chat_id, text, kb(rows))


async def handle_child_callback(session, child, callback):
    bot_user_id, owner_id, token, username, first_name, tid, tname, ttype, welcome, active = child

    callback_id = callback.get("id")
    data = callback.get("data", "")
    msg = callback.get("message", {})
    chat_id = msg.get("chat", {}).get("id")
    message_id = msg.get("message_id")
    user_id = callback.get("from", {}).get("id")

    await answer_callback(session, token, callback_id)

    if not user_id or not chat_id:
        return

    register_child_user(bot_user_id, user_id)
    owner = int(user_id) == int(owner_id)

    if data == "ca_panel":
        if not owner:
            await edit_message(session, token, chat_id, message_id, "شما مدیر این ربات نیستید.")
            return
        await edit_message(session, token, chat_id, message_id, "پنل مدیریت ربات شما:", child_admin_keyboard(bot_user_id, ttype))
        return

    if data == "ca_back":
        await edit_message(session, token, chat_id, message_id, "منوی اصلی:", child_start_keyboard(bot_user_id, ttype, owner))
        return

    if data.startswith("ca_"):
        if not owner:
            await edit_message(session, token, chat_id, message_id, "شما مدیر این ربات نیستید.")
            return

        if data == "ca_welcome":
            set_child_state(bot_user_id, user_id, "wait_welcome")
            await edit_message(session, token, chat_id, message_id, "متن شروع جدید را ارسال کن:")
            return

        if data == "ca_add_product":
            set_child_state(bot_user_id, user_id, "wait_product")
            await edit_message(
                session,
                token,
                chat_id,
                message_id,
                "محصول/خدمت را با این فرمت ارسال کن:\n\nنام محصول | قیمت | توضیحات\n\nمثال:\nممبر تلگرام | 800000 تومان | تحویل ۲۴ ساعته"
            )
            return

        if data == "ca_products":
            await show_child_products(session, child, chat_id, owner)
            return

        if data == "ca_broadcast":
            set_child_state(bot_user_id, user_id, "wait_broadcast")
            await edit_message(session, token, chat_id, message_id, "متن پیام همگانی را ارسال کن:")
            return

        if data == "ca_toggle":
            new_active = 0 if active else 1
            set_child_active(bot_user_id, new_active)
            text = "ربات خاموش شد 🔴" if new_active == 0 else "ربات روشن شد 🟢"
            await edit_message(session, token, chat_id, message_id, text)
            return

    if data == "cu_home":
        await edit_message(session, token, chat_id, message_id, welcome, child_start_keyboard(bot_user_id, ttype, owner))
        return

    if not active and not owner:
        await edit_message(session, token, chat_id, message_id, "این ربات فعلاً غیرفعال است.")
        return

    if data == "cu_products":
        await show_child_products(session, child, chat_id, owner)
        return

    if data == "cu_support":
        await edit_message(
            session,
            token,
            chat_id,
            message_id,
            f"برای پشتیبانی به مدیر ربات پیام بدهید.\nآیدی مالک:\n{owner_id}",
            child_start_keyboard(bot_user_id, ttype, owner)
        )
        return

    if data.startswith("cu_order_"):
        product_id = int(data.replace("cu_order_", ""))
        cur.execute(
            "SELECT id, name, price, description FROM child_products WHERE id=? AND bot_user_id=?",
            (product_id, bot_user_id)
        )
        product = cur.fetchone()
        if not product:
            await edit_message(session, token, chat_id, message_id, "محصول پیدا نشد.")
            return

        pid, name, price, desc = product
        cur.execute("""
            INSERT INTO child_orders(bot_user_id, customer_id, product_id, product_name)
            VALUES(?, ?, ?, ?)
        """, (bot_user_id, user_id, pid, name))
        conn.commit()

        await edit_message(
            session,
            token,
            chat_id,
            message_id,
            f"سفارش شما ثبت شد ✅\n\nمحصول/خدمت:\n{name}\n\nقیمت:\n{price}\n\nمدیر ربات به‌زودی با شما هماهنگ می‌کند."
        )

        await send_message(
            session,
            token,
            owner_id,
            f"سفارش جدید ✅\n\nکاربر: {user_id}\nمحصول/خدمت: {name}\nقیمت: {price}"
        )
        return

    if data.startswith("rps_"):
        user_choice = data.replace("rps_", "")
        bot_choice = random.choice(["سنگ", "کاغذ", "قیچی"])

        if user_choice == bot_choice:
            result = "مساوی شد 😐"
        elif (
            (user_choice == "سنگ" and bot_choice == "قیچی") or
            (user_choice == "کاغذ" and bot_choice == "سنگ") or
            (user_choice == "قیچی" and bot_choice == "کاغذ")
        ):
            result = "تو بردی 🎉"
        else:
            result = "ربات برد 😄"

        await edit_message(
            session,
            token,
            chat_id,
            message_id,
            f"انتخاب تو: {user_choice}\nانتخاب ربات: {bot_choice}\n\nنتیجه: {result}",
            child_start_keyboard(bot_user_id, ttype, owner)
        )
        return


async def child_poller(session, bot_user_id):
    print("child poller started:", bot_user_id)

    while True:
        child = get_child_bot(bot_user_id)
        if not child:
            await asyncio.sleep(5)
            continue

        _, _, token, username, *_ = child

        try:
            offset = get_child_offset(bot_user_id)
            res = await api_call(session, token, "getUpdates", {
                "offset": offset,
                "timeout": 20,
                "allowed_updates": ["message", "callback_query"]
            }, timeout=30)

            if not res.get("ok"):
                print("child error", bot_user_id, res.get("description"))
                await asyncio.sleep(5)
                continue

            for upd in res.get("result", []):
                set_child_offset(bot_user_id, upd["update_id"] + 1)

                child = get_child_bot(bot_user_id)
                if not child:
                    continue

                if "message" in upd:
                    await handle_child_message(session, child, upd["message"])
                elif "callback_query" in upd:
                    await handle_child_callback(session, child, upd["callback_query"])

        except Exception as e:
            print("child_poller error:", bot_user_id, e)
            await asyncio.sleep(5)


async def start_child_task(session, bot_user_id):
    if bot_user_id in child_tasks and not child_tasks[bot_user_id].done():
        return

    child = get_child_bot(bot_user_id)
    if not child:
        return

    token = child[2]
    await delete_webhook(session, token)

    task = asyncio.create_task(child_poller(session, bot_user_id))
    child_tasks[bot_user_id] = task


async def child_task_manager(session):
    while True:
        try:
            bots = get_child_bots(active_only=True)
            for bot in bots:
                bot_user_id = bot[0]
                await start_child_task(session, bot_user_id)
        except Exception as e:
            print("child_task_manager error:", e)

        await asyncio.sleep(15)


# ===================== اجرای اصلی =====================

async def main():
    if BUILDER_BOT_TOKEN == "توکن_ربات_ساز_خودت_را_اینجا_بگذار":
        print("لطفاً اول BUILDER_BOT_TOKEN را داخل فایل bot.py تنظیم کن.")
        return

    async with aiohttp.ClientSession() as session:
        me = await get_me(session, BUILDER_BOT_TOKEN)
        if not me:
            print("توکن ربات‌ساز اشتباه است.")
            return

        print("Bot builder started:", me.get("username"))

        await set_my_commands(session, BUILDER_BOT_TOKEN, [
            {"command": "start", "description": "شروع ربات‌ساز"},
            {"command": "myid", "description": "دریافت آیدی عددی"},
            {"command": "admin", "description": "پنل مدیریت"}
        ])

        await asyncio.gather(
            builder_poller(session),
            child_task_manager(session)
        )


if __name__ == "__main__":
    asyncio.run(main())
