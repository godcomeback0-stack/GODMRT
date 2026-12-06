# ═══════════════════════════════════════════════════════════
#  🤖  TELEGRAM REPORT BOT — FULL WORKING CODE
# ═══════════════════════════════════════════════════════════

import json
import os
import asyncio
from datetime import datetime

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ConversationHandler, ContextTypes, filters,
)

from telethon import TelegramClient
from telethon.errors import SessionPasswordNeededError, FloodWaitError
from telethon.tl import functions, types

import config

# ═══════════════════════════════════════════════════════════
#  📂 STORAGE
# ═══════════════════════════════════════════════════════════
DATA_FILE   = "data.json"
ADMINS_FILE = "admins.json"

def _init_files():
    if not os.path.exists(DATA_FILE):
        with open(DATA_FILE, "w") as f:
            json.dump({"accounts": [], "reports": []}, f, indent=4)
    if not os.path.exists(ADMINS_FILE):
        with open(ADMINS_FILE, "w") as f:
            json.dump({"owners": config.OWNER_IDS, "admins": []}, f, indent=4)
    if not os.path.exists("sessions"):
        os.makedirs("sessions")

_init_files()


def load_data():
    with open(DATA_FILE, "r") as f:
        return json.load(f)

def save_data(data):
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=4)

def load_admins():
    with open(ADMINS_FILE, "r") as f:
        return json.load(f)

def save_admins(data):
    with open(ADMINS_FILE, "w") as f:
        json.dump(data, f, indent=4)

# ═══════════════════════════════════════════════════════════
#  👑 ROLE CHECKS
# ═══════════════════════════════════════════════════════════
def is_owner(uid: int) -> bool:
    if uid in config.OWNER_IDS:
        return True
    return uid in load_admins().get("owners", [])

def is_admin(uid: int) -> bool:
    if is_owner(uid):
        return True
    return uid in load_admins().get("admins", [])

def add_admin_db(uid: int) -> bool:
    d = load_admins()
    if uid in d["admins"]:
        return False
    d["admins"].append(uid)
    save_admins(d)
    return True

def remove_admin_db(uid: int) -> bool:
    d = load_admins()
    if uid not in d["admins"]:
        return False
    d["admins"].remove(uid)
    save_admins(d)
    return True

# ═══════════════════════════════════════════════════════════
#  📌 STATES
# ═══════════════════════════════════════════════════════════
(
    # Add Account
    ADD_PHONE, ADD_OTP, ADD_2FA,
    ADD_USERNAME, ADD_CHANNEL, ADD_ACCOUNT, ADD_ACC_USERID, ADD_CHANNEL_ID,
    # Send Report (5 steps + count + confirm)
    REP_CHANNEL_LINK, REP_CHANNEL_ID, REP_TARGET_USER, REP_TARGET_UID, REP_BOT_USER,
    REPORT_COUNT, CONFIRM_REPORT,
    # Admin
    ADMIN_ADD_ID,
    # Broadcast
    BROADCAST_MSG, BROADCAST_CONFIRM,
) = range(18)

# ═══════════════════════════════════════════════════════════
#  🏠 /START
# ═══════════════════════════════════════════════════════════
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_admin(uid):
        txt = (
            "🚫 *Access Denied*\n\n"
            "━━━━━━━━━━━━━━━━━━━━━━━\n"
            "❌ Aap is bot ke *Owner* ya *Admin* nahi hain.\n\n"
            "📩 Access ke liye bot owner se contact karein."
        )
        if update.message:
            await update.message.reply_text(txt, parse_mode="Markdown")
        else:
            await update.callback_query.edit_message_text(txt, parse_mode="Markdown")
        return

    role = "👑 Owner" if is_owner(uid) else "⭐ Admin"
    keyboard = [
        [InlineKeyboardButton("➕  Aᴅᴅ Aᴄᴄᴏᴜɴᴛ",   callback_data="add_account")],
        [InlineKeyboardButton("📤  Sᴇɴᴅ Rᴇᴘᴏʀᴛ",    callback_data="send_report")],
        [InlineKeyboardButton("📊  Vɪᴇᴡ Aᴄᴄᴏᴜɴᴛꜱ", callback_data="view_accounts")],
        [InlineKeyboardButton("📜  Rᴇᴘᴏʀᴛ Hɪꜱᴛᴏʀʏ",callback_data="report_history")],
    ]
    if is_owner(uid):
        keyboard.append([InlineKeyboardButton("👑  Mᴀɴᴀɢᴇ Aᴅᴍɪɴꜱ", callback_data="manage_admins")])
        keyboard.append([InlineKeyboardButton("📢  Bʀᴏᴀᴅᴄᴀꜱᴛ",     callback_data="broadcast")])

    text = (
        "╔══════════════════════════╗\n"
        "      🤖  *REPORT BOT*  🤖\n"
        "╚══════════════════════════╝\n\n"
        f"👤  *Role:*  {role}\n"
        f"🆔  *ID:*  `{uid}`\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n"
        "✨  Neeche se option chunein  ✨"
    )
    rm = InlineKeyboardMarkup(keyboard)

    if update.message:
        await update.message.reply_text(text, parse_mode="Markdown", reply_markup=rm)
    else:
        await update.callback_query.edit_message_text(text, parse_mode="Markdown", reply_markup=rm)

# ═══════════════════════════════════════════════════════════
#  ➕ ADD ACCOUNT
# ═══════════════════════════════════════════════════════════
async def add_account_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not is_admin(q.from_user.id):
        await q.answer("🚫 Access denied!", show_alert=True)
        return ConversationHandler.END

    context.user_data.clear()
    await q.edit_message_text(
        "╔══════════════════════════╗\n"
        "     ➕  *ADD ACCOUNT*  ➕\n"
        "╚══════════════════════════╝\n\n"
        "📱  *Step 1/7*\n\n"
        "Apna *Phone Number* bhejein\n"
        "_Country code ke saath_\n\n"
        "📌 *Example:*  `+919876543210`",
        parse_mode="Markdown",
    )
    return ADD_PHONE


async def add_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    phone = update.message.text.strip().replace(" ", "")
    if not phone.startswith("+") or len(phone) < 10:
        await update.message.reply_text(
            "⚠️ *Invalid phone!*  Format: `+919876543210`", parse_mode="Markdown"
        )
        return ADD_PHONE

    msg = await update.message.reply_text("🔄 *OTP bheja ja raha hai...*", parse_mode="Markdown")
    uid = update.effective_user.id
    session_path = f"sessions/u{uid}_{phone.replace('+','')}"

    try:
        client = TelegramClient(session_path, config.API_ID, config.API_HASH)
        await client.connect()
        sent = await client.send_code_request(phone)
        context.user_data["client"]  = client
        context.user_data["phone"]   = phone
        context.user_data["hash"]    = sent.phone_code_hash
        context.user_data["session"] = session_path

        await msg.edit_text(
            "╔══════════════════════════╗\n"
            "     🔐  *VERIFY OTP*  🔐\n"
            "╚══════════════════════════╝\n\n"
            f"📱  Phone: `{phone}`\n\n"
            "📨  *Step 2/7*\n\n"
            "Telegram par aaya *OTP* bhejein:\n\n"
            "_Format: `12345`_",
            parse_mode="Markdown",
        )
        return ADD_OTP
    except Exception as e:
        await msg.edit_text(f"❌ *Error!*\n\n`{e}`\n\n/start se dobara.", parse_mode="Markdown")
        return ConversationHandler.END


async def add_otp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    code   = update.message.text.strip()
    client = context.user_data.get("client")
    phone  = context.user_data.get("phone")
    phash  = context.user_data.get("hash")

    msg = await update.message.reply_text("🔄 *Verify ho raha hai...*", parse_mode="Markdown")
    try:
        await client.sign_in(phone, code, phone_code_hash=phash)
        await msg.edit_text(
            "╔══════════════════════════╗\n"
            "     ✅  *LOGIN SUCCESS*  ✅\n"
            "╚══════════════════════════╝\n\n"
            "🎉 Account login ho gaya!\n\n"
            "📝  *Step 3/7*\n\n"
            "Ab apna *Username* bhejein:",
            parse_mode="Markdown",
        )
        return ADD_USERNAME
    except SessionPasswordNeededError:
        await msg.edit_text(
            "╔══════════════════════════╗\n"
            "     🔒  *2FA PASSWORD*  🔒\n"
            "╚══════════════════════════╝\n\n"
            "🔐 2-Step Verification ON hai.\n\n"
            "📝  *Step 2.5/7*\n\n"
            "Apna *password* bhejein:",
            parse_mode="Markdown",
        )
        return ADD_2FA
    except Exception as e:
        await msg.edit_text(f"❌ *OTP galat:*\n`{e}`\n\n/start se dobara.", parse_mode="Markdown")
        return ConversationHandler.END


async def add_2fa(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pwd    = update.message.text.strip()
    client = context.user_data.get("client")
    msg = await update.message.reply_text("🔄 *Password verify...*", parse_mode="Markdown")
    try:
        await client.sign_in(password=pwd)
        await msg.edit_text(
            "╔══════════════════════════╗\n"
            "     ✅  *LOGIN SUCCESS*  ✅\n"
            "╚══════════════════════════╝\n\n"
            "📝  *Step 3/7*\n\n"
            "Ab apna *Username* bhejein:",
            parse_mode="Markdown",
        )
        return ADD_USERNAME
    except Exception as e:
        await msg.edit_text(f"❌ *Password galat:*\n`{e}`\n\n/start se dobara.", parse_mode="Markdown")
        return ConversationHandler.END


async def add_username(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["username"] = update.message.text.strip()
    await update.message.reply_text(
        "✅  Username saved!\n\n📝  *Step 4/7*\n\nAb *Channel* naam bhejein:",
        parse_mode="Markdown",
    )
    return ADD_CHANNEL


async def add_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["channel"] = update.message.text.strip()
    await update.message.reply_text(
        "✅  Channel saved!\n\n📝  *Step 5/7*\n\nAb *Account name* bhejein:",
        parse_mode="Markdown",
    )
    return ADD_ACCOUNT


async def add_account_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["account"] = update.message.text.strip()
    await update.message.reply_text(
        "✅  Account saved!\n\n📝  *Step 6/7*\n\nAb *Account User ID* bhejein:",
        parse_mode="Markdown",
    )
    return ADD_ACC_USERID


async def add_acc_userid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["account_user_id"] = update.message.text.strip()
    await update.message.reply_text(
        "✅  User ID saved!\n\n📝  *Step 7/7*\n\nAb *Channel ID* bhejein:\n_Example: `-1001234567890`_",
        parse_mode="Markdown",
    )
    return ADD_CHANNEL_ID


async def add_channel_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["channel_id"] = update.message.text.strip()
    data = load_data()
    acc = {
        "username":        context.user_data["username"],
        "channel":         context.user_data["channel"],
        "account":         context.user_data["account"],
        "account_user_id": context.user_data["account_user_id"],
        "channel_id":      context.user_data["channel_id"],
        "phone":           context.user_data["phone"],
        "session_file":    context.user_data["session"],
        "added_by":        update.effective_user.id,
        "added_on":        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    data["accounts"].append(acc)
    save_data(data)

    try:
        await context.user_data["client"].disconnect()
    except Exception:
        pass

    await update.message.reply_text(
        "╔══════════════════════════╗\n"
        "   ✅  *ACCOUNT ADDED*  ✅\n"
        "╚══════════════════════════╝\n\n"
        f"👤  *Username:*  `{acc['username']}`\n"
        f"📢  *Channel:*  `{acc['channel']}`\n"
        f"💼  *Account:*  `{acc['account']}`\n"
        f"🆔  *User ID:*  `{acc['account_user_id']}`\n"
        f"🔗  *Channel ID:*  `{acc['channel_id']}`\n"
        f"📱  *Phone:*  `{acc['phone']}`\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📦  *Total Accounts:*  `{len(data['accounts'])}`\n\n"
        "✨ /start se menu par wapas",
        parse_mode="Markdown",
    )
    context.user_data.clear()
    return ConversationHandler.END

# ═══════════════════════════════════════════════════════════
#  📤 SEND REPORT — 5 steps + count + confirm
# ═══════════════════════════════════════════════════════════
async def send_report_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not is_admin(q.from_user.id):
        await q.answer("🚫 Access denied!", show_alert=True)
        return ConversationHandler.END

    data = load_data()
    if not data["accounts"]:
        await q.edit_message_text(
            "⚠️  *Koi account nahi hai!*\n\nPehle *➕ Add Account* karein.",
            parse_mode="Markdown",
        )
        return ConversationHandler.END

    context.user_data["report_data"] = {}

    await q.edit_message_text(
        "╔══════════════════════════╗\n"
        "    📤  *SEND REPORT*  📤\n"
        "╚══════════════════════════╝\n\n"
        "📝  *Step 1/5*\n\n"
        "🔗  *Channel Link / Username* bhejein:\n\n"
        "📌 Example:\n"
        "•  `https://t.me/mychannel`\n"
        "•  `@mychannel`",
        parse_mode="Markdown",
    )
    return REP_CHANNEL_LINK


async def rep_get_channel_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["report_data"]["channel_link"] = update.message.text.strip()
    await update.message.reply_text(
        "✅  Channel link saved!\n\n"
        "📝  *Step 2/5*\n\n"
        "🆔  *Channel ID* bhejein:\n\n"
        "📌 Example: `-1001234567890`",
        parse_mode="Markdown",
    )
    return REP_CHANNEL_ID


async def rep_get_channel_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["report_data"]["channel_id"] = update.message.text.strip()
    await update.message.reply_text(
        "✅  Channel ID saved!\n\n"
        "📝  *Step 3/5*\n\n"
        "👤  *Target Username* bhejein:\n"
        "_Jise report karna hai_\n\n"
        "📌 Example: `@targetuser`",
        parse_mode="Markdown",
    )
    return REP_TARGET_USER


async def rep_get_target_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["report_data"]["target_user"] = update.message.text.strip()
    await update.message.reply_text(
        "✅  Target username saved!\n\n"
        "📝  *Step 4/5*\n\n"
        "🆔  *Target User ID* bhejein:\n\n"
        "📌 Example: `123456789`",
        parse_mode="Markdown",
    )
    return REP_TARGET_UID


async def rep_get_target_uid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["report_data"]["target_uid"] = update.message.text.strip()
    await update.message.reply_text(
        "✅  Target User ID saved!\n\n"
        "📝  *Step 5/5*\n\n"
        "🤖  *Bot Username* bhejein:\n"
        "_Reporter bot ka username_\n\n"
        "📌 Example: `@myreportbot`",
        parse_mode="Markdown",
    )
    return REP_BOT_USER


async def rep_get_bot_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["report_data"]["bot_user"] = update.message.text.strip()
    rd = context.user_data["report_data"]
    data = load_data()

    await update.message.reply_text(
        "╔══════════════════════════╗\n"
        "   ✅  *DETAILS SAVED*  ✅\n"
        "╚══════════════════════════╝\n\n"
        f"🔗  *Channel:*  `{rd['channel_link']}`\n"
        f"🆔  *Channel ID:*  `{rd['channel_id']}`\n"
        f"👤  *Target:*  `{rd['target_user']}`\n"
        f"🆔  *Target UID:*  `{rd['target_uid']}`\n"
        f"🤖  *Bot:*  `{rd['bot_user']}`\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📦  *Available Accounts:*  `{len(data['accounts'])}`\n"
        f"🔢  *Max Reports:*  `{config.MAX_REPORTS:,}`\n\n"
        "❓  *Kitni reports bhejni hain?*\n"
        "Number bhejein (jaise `100` ya `50000`)",
        parse_mode="Markdown",
    )
    return REPORT_COUNT


async def report_count(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip().replace(",", "").replace("_", "")
    if not text.isdigit() or int(text) <= 0:
        await update.message.reply_text("⚠️  Valid number bhejein (jaise `100`)", parse_mode="Markdown")
        return REPORT_COUNT

    count = int(text)
    data  = load_data()
    total = len(data["accounts"])

    if count > config.MAX_REPORTS:
        await update.message.reply_text(
            f"⚠️  *Max limit:* `{config.MAX_REPORTS:,}`", parse_mode="Markdown"
        )
        return REPORT_COUNT

    if count > total:
        await update.message.reply_text(
            f"⚠️  Aapke paas sirf `{total:,}` accounts hain.", parse_mode="Markdown"
        )
        return REPORT_COUNT

    context.user_data["pending_count"] = count

    if count >= 1000:
        await update.message.reply_text(
            "╔══════════════════════════╗\n"
            "    ⚠️  *CONFIRMATION*  ⚠️\n"
            "╚══════════════════════════╝\n\n"
            f"📦  *Total:*  `{count:,}` reports\n"
            f"⏱  *Est:*  `{count // 60}` min+\n\n"
            "✅  Confirm ke liye *YES*\n"
            "❌  Cancel ke liye  /cancel",
            parse_mode="Markdown",
        )
        return CONFIRM_REPORT

    return await start_reporting(update, context, count, data)


async def confirm_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    t = update.message.text.strip().upper()
    count = context.user_data.get("pending_count")
    if not count:
        await update.message.reply_text("⚠️ /start se dobara.")
        return ConversationHandler.END
    if t == "YES":
        return await start_reporting(update, context, count, load_data())
    if t in ("NO", "/CANCEL"):
        await update.message.reply_text("❌ Cancelled.")
        return ConversationHandler.END
    await update.message.reply_text("⚠️ *YES* ya *NO* bhejein.", parse_mode="Markdown")
    return CONFIRM_REPORT


async def start_reporting(update, context, count, data):
    accounts = data["accounts"]
    total_acc = len(accounts)
    rd = context.user_data.get("report_data", {})

    status_msg = await update.message.reply_text(
        "╔══════════════════════════╗\n"
        "   ⏳  *REPORTS CHALU...*  ⏳\n"
        "╚══════════════════════════╝\n\n"
        f"📦  *Total:*  `{count:,}`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n"
        "✅  *Success:*  `0`\n"
        "❌  *Failed:*  `0`\n"
        f"📊  *Progress:*  `0/{count:,}` (0%)\n"
        "[░░░░░░░░░░]\n"
        "━━━━━━━━━━━━━━━━━━━━━━━",
        parse_mode="Markdown",
    )

    sent, failed = 0, 0
    failed_list = []
    start_t = datetime.now()

    if count <= 50:        step = 1
    elif count <= 500:     step = 10
    elif count <= 5000:    step = 50
    elif count <= 50000:   step = 500
    else:                  step = 5000

    for i in range(count):
        acc = accounts[i % total_acc]
        current = i + 1
        try:
            client = TelegramClient(acc["session_file"], config.API_ID, config.API_HASH)
            await client.connect()

            if not await client.is_user_authorized():
                raise Exception("Session expired")

            # Target resolve
            target_str = rd.get("target_user") or rd.get("channel_link") or ""
            entity = None
            try:
                if target_str:
                    entity = await client.get_entity(target_str)
            except Exception:
                pass

            if entity is None:
                try:
                    entity = await client.get_entity(int(rd.get("channel_id", 0)))
                except Exception:
                    pass

            if entity is None:
                raise Exception("Target not found")

            # Last message ID
            try:
                msgs = await client.get_messages(entity, limit=1)
                msg_id = msgs[0].id if msgs else 1
            except Exception:
                msg_id = 1

            # Report bhejein
            await client(functions.messages.ReportRequest(
                peer=entity,
                id=[msg_id],
                reason=types.InputReportReasonSpam(),
                message=f"Report via {rd.get('bot_user', 'bot')}",
            ))
            await client.disconnect()

            data["reports"].append({
                "channel_link": rd.get("channel_link"),
                "channel_id":   rd.get("channel_id"),
                "target_user":  rd.get("target_user"),
                "target_uid":   rd.get("target_uid"),
                "bot_user":     rd.get("bot_user"),
                "account_used": acc["username"],
                "sent_on": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "sent_by": update.effective_user.id,
                "status": "sent",
            })
            sent += 1
            icon, lname = "✅", rd.get("target_user", "-")

        except FloodWaitError as e:
            await asyncio.sleep(e.seconds)
            failed += 1
            failed_list.append(acc["username"])
            icon, lname = "⏳", rd.get("target_user", "-")
        except Exception as e:
            failed += 1
            failed_list.append(acc["username"])
            icon, lname = "❌", rd.get("target_user", "-")
            print(f"Fail: {e}")

        if current % step == 0 or current == count:
            pct = int((current / count) * 100)
            bar = "█" * (pct // 10) + "░" * (10 - pct // 10)
            el  = (datetime.now() - start_t).total_seconds()
            spd = current / el if el > 0 else 0
            rem = int((count - current) / spd) if spd > 0 else 0
            if rem > 3600:  eta = f"{rem // 3600}h {(rem % 3600) // 60}m"
            elif rem > 60:  eta = f"{rem // 60}m {rem % 60}s"
            else:           eta = f"{rem}s"

            try:
                await status_msg.edit_text(
                    "╔══════════════════════════╗\n"
                    "   ⏳  *REPORTS CHALU...*  ⏳\n"
                    "╚══════════════════════════╝\n\n"
                    f"📦  *Total:*  `{count:,}`\n"
                    "━━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"✅  *Success:*  `{sent:,}`\n"
                    f"❌  *Failed:*  `{failed:,}`\n"
                    f"📊  *Progress:*  `{current:,}/{count:,}` ({pct}%)\n"
                    f"[{bar}]\n"
                    f"⚡  *Speed:*  `{spd:.1f}/s`\n"
                    f"⏱  *ETA:*  `{eta}`\n"
                    "━━━━━━━━━━━━━━━━━━━━━━━\n"
                    f"{icon}  *Last:*  `{lname}`",
                    parse_mode="Markdown",
                )
            except Exception:
                await asyncio.sleep(2)

        if current % 1000 == 0:
            save_data(data)

    save_data(data)
    total_t = (datetime.now() - start_t).total_seconds()
    if total_t > 3600:  tstr = f"{int(total_t // 3600)}h {int((total_t % 3600) // 60)}m"
    elif total_t > 60:  tstr = f"{int(total_t // 60)}m {int(total_t % 60)}s"
    else:               tstr = f"{int(total_t)}s"

    final = (
        "╔══════════════════════════╗\n"
        "   ✅  *TASK COMPLETE!*  ✅\n"
        "╚══════════════════════════╝\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📦  *Requested:*  `{count:,}`\n"
        f"✅  *Success:*  `{sent:,}`\n"
        f"❌  *Failed:*  `{failed:,}`\n"
        f"📊  *Rate:*  `{int((sent / count) * 100)}%`\n"
        f"⚡  *Speed:*  `{sent / total_t:.1f}/s`\n"
        f"⏱  *Time:*  `{tstr}`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📚  *Total in DB:*  `{len(data['reports']):,}`"
    )
    if failed_list:
        final += f"\n\n❌  *{len(failed_list):,} failed*"
        for n in failed_list[:5]:
            final += f"\n•  `{n}`"
        if len(failed_list) > 5:
            final += f"\n•  ...aur {len(failed_list) - 5:,}"

    await status_msg.edit_text(final, parse_mode="Markdown")
    context.user_data.clear()
    return ConversationHandler.END

# ═══════════════════════════════════════════════════════════
#  📊 VIEW ACCOUNTS
# ═══════════════════════════════════════════════════════════
async def view_accounts(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not is_admin(q.from_user.id):
        await q.answer("🚫 Access denied!", show_alert=True)
        return

    data = load_data()
    if not data["accounts"]:
        await q.edit_message_text("⚠️  *Koi account nahi hai.*", parse_mode="Markdown")
        return

    text = (
        "╔══════════════════════════╗\n"
        "   📊  *ALL ACCOUNTS*  📊\n"
        "╚══════════════════════════╝\n\n"
        f"📦  *Total:*  `{len(data['accounts'])}`\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    )
    for i, a in enumerate(data["accounts"][:30], 1):
        text += (
            f"*{i}.*  👤  `{a['username']}`\n"
            f"      📢  `{a['channel']}`\n"
            f"      💼  `{a['account']}`\n"
            f"      🆔  `{a['account_user_id']}`\n"
            f"      🔗  `{a['channel_id']}`\n"
            f"      📱  `{a.get('phone', 'N/A')}`\n\n"
        )
    if len(data["accounts"]) > 30:
        text += f"_...aur {len(data['accounts']) - 30} accounts_\n"

    await q.edit_message_text(text, parse_mode="Markdown")

# ═══════════════════════════════════════════════════════════
#  📜 REPORT HISTORY
# ═══════════════════════════════════════════════════════════
async def report_history(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not is_admin(q.from_user.id):
        await q.answer("🚫 Access denied!", show_alert=True)
        return

    data = load_data()
    reports = data.get("reports", [])
    if not reports:
        await q.edit_message_text("📭  *Koi report history nahi hai.*", parse_mode="Markdown")
        return

    last = reports[-15:][::-1]
    text = (
        "╔══════════════════════════╗\n"
        "   📜  *REPORT HISTORY*  📜\n"
        "╚══════════════════════════╝\n\n"
        f"📚  *Total Reports:*  `{len(reports):,}`\n"
        f"👀  *Last 15 dikha rahe hain:*\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━\n"
    )
    for i, r in enumerate(last, 1):
        text += (
            f"*{i}.*  👤  `{r.get('target_user', '-')}`\n"
            f"      🆔  `{r.get('target_uid', '-')}`\n"
            f"      🤖  `{r.get('bot_user', '-')}`\n"
            f"      💼  `{r.get('account_used', '-')}`\n"
            f"      ⏰  `{r.get('sent_on', '-')}`\n\n"
        )
    await q.edit_message_text(text, parse_mode="Markdown")

# ═══════════════════════════════════════════════════════════
#  👑 MANAGE ADMINS (owner)
# ═══════════════════════════════════════════════════════════
async def manage_admins(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not is_owner(q.from_user.id):
        await q.answer("🚫 Sirf owner!", show_alert=True)
        return

    admins = load_admins()["admins"]
    text = (
        "╔══════════════════════════╗\n"
        "  👑  *ADMIN MANAGEMENT*  👑\n"
        "╚══════════════════════════╝\n\n"
        f"📋  *Total Admins:*  `{len(admins)}`\n\n"
    )
    if admins:
        for a in admins:
            text += f"⭐  `{a}`\n"
    else:
        text += "_Koi admin nahi hai_\n"

    kb = [
        [InlineKeyboardButton("➕  Aᴅᴅ Aᴅᴍɪɴ",    callback_data="add_admin")],
        [InlineKeyboardButton("➖  Rᴇᴍᴏᴠᴇ Aᴅᴍɪɴ", callback_data="remove_admin")],
        [InlineKeyboardButton("🔙  Bᴀᴄᴋ",         callback_data="back_main")],
    ]
    await q.edit_message_text(text, parse_mode="Markdown", reply_markup=InlineKeyboardMarkup(kb))


async def add_admin_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not is_owner(q.from_user.id):
        await q.answer("🚫 Sirf owner!", show_alert=True)
        return ConversationHandler.END

    await q.edit_message_text(
        "╔══════════════════════════╗\n"
        "    ➕  *ADD ADMIN*  ➕\n"
        "╚══════════════════════════╝\n\n"
        "🆔  Naye admin ka *Telegram User ID* bhejein:\n\n"
        "_Tip: @userinfobot se ID milega_\n\n"
        "❌ Cancel: /cancel",
        parse_mode="Markdown",
    )
    return ADMIN_ADD_ID


async def receive_admin_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("🚫 Sirf owner!")
        return ConversationHandler.END

    t = update.message.text.strip()
    if not t.isdigit():
        await update.message.reply_text("⚠️ Numeric user ID bhejein.")
        return ADMIN_ADD_ID

    uid = int(t)
    if is_owner(uid):
        await update.message.reply_text("ℹ️ Ye already owner hai.")
        return ConversationHandler.END
    if add_admin_db(uid):
        await update.message.reply_text(
            f"✅  *Admin Added!*\n\n⭐  `{uid}` ab bot use kar sakta hai.",
            parse_mode="Markdown",
        )
    else:
        await update.message.reply_text(f"ℹ️ `{uid}` already admin hai.", parse_mode="Markdown")
    return ConversationHandler.END


async def remove_admin_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not is_owner(q.from_user.id):
        await q.answer("🚫 Sirf owner!", show_alert=True)
        return

    admins = load_admins()["admins"]
    if not admins:
        await q.edit_message_text("ℹ️ Koi admin nahi hai.")
        return

    kb = [[InlineKeyboardButton(f"❌  {a}", callback_data=f"rm_{a}")] for a in admins]
    kb.append([InlineKeyboardButton("🔙  Bᴀᴄᴋ", callback_data="manage_admins")])
    await q.edit_message_text(
        "➖  *Remove Admin*\n\nJise remove karna hai us par click karein:",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(kb),
    )


async def confirm_remove(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not is_owner(q.from_user.id):
        await q.answer("🚫 Sirf owner!", show_alert=True)
        return
    uid = int(q.data.replace("rm_", ""))
    if remove_admin_db(uid):
        await q.edit_message_text(f"✅  `{uid}` admin se hata diya.", parse_mode="Markdown")
    else:
        await q.edit_message_text("⚠️ Remove nahi ho paya.")

# ═══════════════════════════════════════════════════════════
#  📢 BROADCAST (owner only)
# ═══════════════════════════════════════════════════════════
async def broadcast_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    if not is_owner(q.from_user.id):
        await q.answer("🚫 Sirf owner!", show_alert=True)
        return ConversationHandler.END

    await q.edit_message_text(
        "╔══════════════════════════╗\n"
        "    📢  *BROADCAST*  📢\n"
        "╚══════════════════════════╝\n\n"
        "✉️  *Message bhejein* jo sab admins ko bhejna hai.\n\n"
        "📌 Text, Photo, Video, Sticker — kuch bhi bhej sakte hain.\n\n"
        "❌ Cancel: /cancel",
        parse_mode="Markdown",
    )
    return BROADCAST_MSG


async def broadcast_receive(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_owner(update.effective_user.id):
        await update.message.reply_text("🚫 Sirf owner!")
        return ConversationHandler.END

    context.user_data["broadcast_msg"] = update.message
    admins = load_admins().get("admins", [])
    total  = len(admins)

    await update.message.reply_text(
        "╔══════════════════════════╗\n"
        "   ⚠️  *CONFIRM BROADCAST*  ⚠️\n"
        "╚══════════════════════════╝\n\n"
        f"👥  *Recipients:*  `{total}` admins\n\n"
        "✅  Bhejne ke liye *YES*\n"
        "❌  Cancel ke liye  /cancel",
        parse_mode="Markdown",
    )
    return BROADCAST_CONFIRM


async def broadcast_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    t = update.message.text.strip().upper()
    if t not in ("YES", "NO", "/CANCEL"):
        await update.message.reply_text("⚠️ *YES* ya *NO* bhejein.", parse_mode="Markdown")
        return BROADCAST_CONFIRM

    if t != "YES":
        await update.message.reply_text("❌ Broadcast cancelled.")
        context.user_data.clear()
        return ConversationHandler.END

    orig = context.user_data.get("broadcast_msg")
    admins = load_admins().get("admins", [])
    total = len(admins)

    status = await update.message.reply_text(
        "⏳  *Broadcasting chalu...*\n\n"
        f"📤  `0/{total}`",
        parse_mode="Markdown",
    )

    sent, failed = 0, 0
    for i, uid in enumerate(admins, 1):
        try:
            await orig.copy(chat_id=uid)
            sent += 1
        except Exception as e:
            failed += 1
            print(f"Broadcast fail {uid}: {e}")

        if i % 5 == 0 or i == total:
            try:
                await status.edit_text(
                    "⏳  *Broadcasting chalu...*\n\n"
                    f"✅  *Sent:*  `{sent}`\n"
                    f"❌  *Failed:*  `{failed}`\n"
                    f"📊  *Progress:*  `{i}/{total}`",
                    parse_mode="Markdown",
                )
            except Exception:
                pass
        await asyncio.sleep(0.05)

    await status.edit_text(
        "╔══════════════════════════╗\n"
        "   ✅  *BROADCAST DONE*  ✅\n"
        "╚══════════════════════════╝\n\n"
        f"✅  *Sent:*  `{sent}`\n"
        f"❌  *Failed:*  `{failed}`\n"
        f"📦  *Total:*  `{total}`",
        parse_mode="Markdown",
    )
    context.user_data.clear()
    return ConversationHandler.END

# ═══════════════════════════════════════════════════════════
#  🔙 BACK / ❌ CANCEL
# ═══════════════════════════════════════════════════════════
async def back_main(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.callback_query.answer()
    await start(update, context)


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message:
        await update.message.reply_text("❌  Cancelled.", parse_mode="Markdown")
    context.user_data.clear()
    return ConversationHandler.END

# ═══════════════════════════════════════════════════════════
#  🚀 MAIN
# ═══════════════════════════════════════════════════════════
def main():
    app = Application.builder().token(config.BOT_TOKEN).build()

    add_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(add_account_start, pattern="^add_account$")],
        states={
            ADD_PHONE:      [MessageHandler(filters.TEXT & ~filters.COMMAND, add_phone)],
            ADD_OTP:        [MessageHandler(filters.TEXT & ~filters.COMMAND, add_otp)],
            ADD_2FA:        [MessageHandler(filters.TEXT & ~filters.COMMAND, add_2fa)],
            ADD_USERNAME:   [MessageHandler(filters.TEXT & ~filters.COMMAND, add_username)],
            ADD_CHANNEL:    [MessageHandler(filters.TEXT & ~filters.COMMAND, add_channel)],
            ADD_ACCOUNT:    [MessageHandler(filters.TEXT & ~filters.COMMAND, add_account_name)],
            ADD_ACC_USERID: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_acc_userid)],
            ADD_CHANNEL_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_channel_id)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    report_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(send_report_start, pattern="^send_report$")],
        states={
            REP_CHANNEL_LINK: [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_get_channel_link)],
            REP_CHANNEL_ID:   [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_get_channel_id)],
            REP_TARGET_USER:  [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_get_target_user)],
            REP_TARGET_UID:   [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_get_target_uid)],
            REP_BOT_USER:     [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_get_bot_user)],
            REPORT_COUNT:     [MessageHandler(filters.TEXT & ~filters.COMMAND, report_count)],
            CONFIRM_REPORT:   [MessageHandler(filters.TEXT & ~filters.COMMAND, confirm_report)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    admin_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(add_admin_start, pattern="^add_admin$")],
        states={
            ADMIN_ADD_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, receive_admin_id)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    broadcast_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(broadcast_start, pattern="^broadcast$")],
        states={
            BROADCAST_MSG:     [MessageHandler(filters.ALL & ~filters.COMMAND, broadcast_receive)],
            BROADCAST_CONFIRM: [MessageHandler(filters.TEXT & ~filters.COMMAND, broadcast_confirm)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(add_conv)
    app.add_handler(report_conv)
    app.add_handler(admin_conv)
    app.add_handler(broadcast_conv)

    app.add_handler(CallbackQueryHandler(view_accounts,      pattern="^view_accounts$"))
    app.add_handler(CallbackQueryHandler(report_history,     pattern="^report_history$"))
    app.add_handler(CallbackQueryHandler(manage_admins,      pattern="^manage_admins$"))
    app.add_handler(CallbackQueryHandler(remove_admin_start, pattern="^remove_admin$"))
    app.add_handler(CallbackQueryHandler(confirm_remove,     pattern=r"^rm_\d+$"))
    app.add_handler(CallbackQueryHandler(back_main,          pattern="^back_main$"))

    print("╔══════════════════════════╗")
    print("   🤖  BOT STARTED  ✅")
    print("╚══════════════════════════╝")
    app.run_polling()


if __name__ == "__main__":
    main()
