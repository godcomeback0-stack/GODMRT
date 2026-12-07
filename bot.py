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
#  📂 STORAGE SETUP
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

def is_owner(uid: int) -> bool:
    if uid in config.OWNER_IDS: return True
    return uid in load_admins().get("owners", [])

def is_admin(uid: int) -> bool:
    return is_owner(uid) or uid in load_admins().get("admins", [])

# ═══════════════════════════════════════════════════════════
#  📌 STATES
# ═══════════════════════════════════════════════════════════
(
    # Add Account
    ADD_PHONE, ADD_OTP, ADD_2FA,
    ADD_USERNAME, ADD_CHANNEL, ADD_ACCOUNT, ADD_ACC_USERID, ADD_CHANNEL_ID,
    # Report Channel
    REP_CH_LINK, REP_CH_TARGET, REP_CH_DESC, REP_CH_ACC_COUNT, REP_CH_REP_COUNT,
    # Report Account
    REP_AC_TARGET, REP_AC_USER, REP_AC_DESC, REP_AC_ACC_COUNT, REP_AC_REP_COUNT,
    # Report Bot
    REP_BOT_TARGET, REP_BOT_USER, REP_BOT_DESC, REP_BOT_ACC_COUNT, REP_BOT_REP_COUNT,
) = range(23)

# ═══════════════════════════════════════════════════════════
#  🏠 /START MENU
# ═══════════════════════════════════════════════════════════
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_admin(uid):
        await update.message.reply_text("🚫 *Access Denied*\n\nAap is bot ke admin nahi hain.", parse_mode="Markdown")
        return

    kb = [
        [InlineKeyboardButton("📢  Rᴇᴘᴏʀᴛ Cʜᴀɴɴᴇʟ", callback_data="rep_channel")],
        [InlineKeyboardButton("👤  Rᴇᴘᴏʀᴛ Aᴄᴄᴏᴜɴᴛ", callback_data="rep_account")],
        [InlineKeyboardButton("🤖  Rᴇᴘᴏʀᴛ Bᴏᴛ", callback_data="rep_bot")],
        [InlineKeyboardButton("➕  Aᴅᴅ Aᴄᴄᴏᴜɴᴛ", callback_data="add_account")],
    ]
    
    await update.message.reply_text(
        "╔══════════════════════════╗\n"
        "      🤖  *REPORT BOT*  🤖\n"
        "╚══════════════════════════╝\n\n"
        "✨ Neeche se option chunein:",
        reply_markup=InlineKeyboardMarkup(kb),
        parse_mode="Markdown"
    )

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
    await q.edit_message_text("📱 *Step 1/7:* Apna *Phone Number* bhejein (Country code ke saath, e.g. `+919876543210`):", parse_mode="Markdown")
    return ADD_PHONE

async def add_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    phone = update.message.text.strip().replace(" ", "")
    msg = await update.message.reply_text("🔄 *OTP bheja ja raha hai...*", parse_mode="Markdown")
    session_path = f"sessions/u{update.effective_user.id}_{phone.replace('+','')}"
    try:
        client = TelegramClient(session_path, config.API_ID, config.API_HASH)
        await client.connect()
        sent = await client.send_code_request(phone)
        context.user_data.update({"client": client, "phone": phone, "hash": sent.phone_code_hash, "session": session_path})
        await msg.edit_text("📨 *Step 2/7:* Telegram par aaya *OTP* bhejein:", parse_mode="Markdown")
        return ADD_OTP
    except Exception as e:
        await msg.edit_text(f"❌ Error: `{e}`", parse_mode="Markdown")
        return ConversationHandler.END

async def add_otp(update: Update, context: ContextTypes.DEFAULT_TYPE):
    code = update.message.text.strip()
    client = context.user_data.get("client")
    phone = context.user_data.get("phone")
    msg = await update.message.reply_text("🔄 *Verify ho raha hai...*", parse_mode="Markdown")
    try:
        await client.sign_in(phone, code, phone_code_hash=context.user_data.get("hash"))
        await msg.edit_text("✅ Login Success!\n\n📝 *Step 3/7:* Apna *Username* bhejein:", parse_mode="Markdown")
        return ADD_USERNAME
    except SessionPasswordNeededError:
        await msg.edit_text("🔐 *Step 2.5/7:* 2-Step Verification ON hai. Apna *Password* bhejein:", parse_mode="Markdown")
        return ADD_2FA
    except Exception as e:
        await msg.edit_text(f"❌ OTP galat: `{e}`", parse_mode="Markdown")
        return ConversationHandler.END

async def add_2fa(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pwd = update.message.text.strip()
    client = context.user_data.get("client")
    msg = await update.message.reply_text("🔄 *Password verify...*", parse_mode="Markdown")
    try:
        await client.sign_in(password=pwd)
        await msg.edit_text("✅ Login Success!\n\n📝 *Step 3/7:* Apna *Username* bhejein:", parse_mode="Markdown")
        return ADD_USERNAME
    except Exception as e:
        await msg.edit_text(f"❌ Password galat: `{e}`", parse_mode="Markdown")
        return ConversationHandler.END

async def add_username(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["username"] = update.message.text.strip()
    await update.message.reply_text("✅ Saved.\n\n📝 *Step 4/7:* *Channel name* bhejein:", parse_mode="Markdown")
    return ADD_CHANNEL

async def add_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["channel"] = update.message.text.strip()
    await update.message.reply_text("✅ Saved.\n\n📝 *Step 5/7:* *Account name* bhejein:", parse_mode="Markdown")
    return ADD_ACCOUNT

async def add_account_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["account"] = update.message.text.strip()
    await update.message.reply_text("✅ Saved.\n\n📝 *Step 6/7:* *Account User ID* bhejein:", parse_mode="Markdown")
    return ADD_ACC_USERID

async def add_acc_userid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["account_user_id"] = update.message.text.strip()
    await update.message.reply_text("✅ Saved.\n\n📝 *Step 7/7:* *Channel ID* bhejein (e.g. `-1001234567890`):", parse_mode="Markdown")
    return ADD_CHANNEL_ID

async def add_channel_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["channel_id"] = update.message.text.strip()
    data = load_data()
    acc = {
        "username": context.user_data["username"], "channel": context.user_data["channel"],
        "account": context.user_data["account"], "account_user_id": context.user_data["account_user_id"],
        "channel_id": context.user_data["channel_id"], "phone": context.user_data["phone"],
        "session_file": context.user_data["session"]
    }
    data["accounts"].append(acc)
    save_data(data)
    await context.user_data["client"].disconnect()
    await update.message.reply_text(f"✅ *Account Added!*\n\nTotal Accounts: `{len(data['accounts'])}`", parse_mode="Markdown")
    return ConversationHandler.END

# ═══════════════════════════════════════════════════════════
#  📢 REPORT CHANNEL FLOW
# ═══════════════════════════════════════════════════════════
async def rep_ch_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.callback_query.answer()
    context.user_data.clear()
    await update.callback_query.edit_message_text("📢 *Report Channel*\n\n🔗 *Step 1/5:* Target Channel Link ya Username bhejein:", parse_mode="Markdown")
    return REP_CH_LINK

async def rep_ch_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["target_link"] = update.message.text.strip()
    await update.message.reply_text("✅ Saved.\n\n🎯 *Step 2/5:* Kis par report karna hai? (Target Username/ID):", parse_mode="Markdown")
    return REP_CH_TARGET

async def rep_ch_target(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["target"] = update.message.text.strip()
    await update.message.reply_text("✅ Saved.\n\n📝 *Step 3/5:* Report ki *Description* (Reason) bhejein:", parse_mode="Markdown")
    return REP_CH_DESC

async def rep_ch_desc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["desc"] = update.message.text.strip()
    await update.message.reply_text("✅ Saved.\n\n👥 *Step 4/5:* Kitne *Accounts* se report bhejni hai?", parse_mode="Markdown")
    return REP_CH_ACC_COUNT

async def rep_ch_acc_count(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.text.isdigit(): return REP_CH_ACC_COUNT
    context.user_data["acc_count"] = int(update.message.text)
    await update.message.reply_text("✅ Saved.\n\n🔢 *Step 5/5:* Kitni *Total Reports* bhejni hain?", parse_mode="Markdown")
    return REP_CH_REP_COUNT

async def rep_ch_rep_count(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.text.isdigit(): return REP_CH_REP_COUNT
    context.user_data["rep_count"] = int(update.message.text)
    return await execute_reporting(update, context, "Channel")

# ═══════════════════════════════════════════════════════════
#  👤 REPORT ACCOUNT FLOW
# ═══════════════════════════════════════════════════════════
async def rep_ac_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.callback_query.answer()
    context.user_data.clear()
    await update.callback_query.edit_message_text("👤 *Report Account*\n\n🎯 *Step 1/5:* Target Account Username bhejein:", parse_mode="Markdown")
    return REP_AC_TARGET

async def rep_ac_target(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["target_link"] = update.message.text.strip()
    await update.message.reply_text("✅ Saved.\n\n🎯 *Step 2/5:* Kis par report karna hai? (Target Username/ID):", parse_mode="Markdown")
    return REP_AC_USER

async def rep_ac_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["target"] = update.message.text.strip()
    await update.message.reply_text("✅ Saved.\n\n📝 *Step 3/5:* Report ki *Description* bhejein:", parse_mode="Markdown")
    return REP_AC_DESC

async def rep_ac_desc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["desc"] = update.message.text.strip()
    await update.message.reply_text("✅ Saved.\n\n👥 *Step 4/5:* Kitne *Accounts* se report bhejni hai?", parse_mode="Markdown")
    return REP_AC_ACC_COUNT

async def rep_ac_acc_count(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.text.isdigit(): return REP_AC_ACC_COUNT
    context.user_data["acc_count"] = int(update.message.text)
    await update.message.reply_text("✅ Saved.\n\n🔢 *Step 5/5:* Kitni *Total Reports* bhejni hain?", parse_mode="Markdown")
    return REP_AC_REP_COUNT

async def rep_ac_rep_count(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.text.isdigit(): return REP_AC_REP_COUNT
    context.user_data["rep_count"] = int(update.message.text)
    return await execute_reporting(update, context, "Account")

# ═══════════════════════════════════════════════════════════
#  🤖 REPORT BOT FLOW
# ═══════════════════════════════════════════════════════════
async def rep_bot_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.callback_query.answer()
    context.user_data.clear()
    await update.callback_query.edit_message_text("🤖 *Report Bot*\n\n🔗 *Step 1/5:* Target Bot Username bhejein:", parse_mode="Markdown")
    return REP_BOT_TARGET

async def rep_bot_target(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["target_link"] = update.message.text.strip()
    await update.message.reply_text("✅ Saved.\n\n🎯 *Step 2/5:* Kis par report karna hai? (Target Username/ID):", parse_mode="Markdown")
    return REP_BOT_USER

async def rep_bot_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["target"] = update.message.text.strip()
    await update.message.reply_text("✅ Saved.\n\n📝 *Step 3/5:* Report ki *Description* bhejein:", parse_mode="Markdown")
    return REP_BOT_DESC

async def rep_bot_desc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["desc"] = update.message.text.strip()
    await update.message.reply_text("✅ Saved.\n\n👥 *Step 4/5:* Kitne *Accounts* se report bhejni hai?", parse_mode="Markdown")
    return REP_BOT_ACC_COUNT

async def rep_bot_acc_count(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.text.isdigit(): return REP_BOT_ACC_COUNT
    context.user_data["acc_count"] = int(update.message.text)
    await update.message.reply_text("✅ Saved.\n\n🔢 *Step 5/5:* Kitni *Total Reports* bhejni hain?", parse_mode="Markdown")
    return REP_BOT_REP_COUNT

async def rep_bot_rep_count(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.text.isdigit(): return REP_BOT_REP_COUNT
    context.user_data["rep_count"] = int(update.message.text)
    return await execute_reporting(update, context, "Bot")

# ═══════════════════════════════════════════════════════════
#  🚀 UNLIMITED REPORT EXECUTION (REAL LOGIC)
# ═══════════════════════════════════════════════════════════
async def execute_reporting(update: Update, context: ContextTypes.DEFAULT_TYPE, r_type: str):
    data = load_data()
    total_db_accs = len(data["accounts"])
    acc_count = context.user_data.get("acc_count", 1)
    rep_count = context.user_data.get("rep_count", 1)
    
    if total_db_accs == 0:
        await update.message.reply_text("⚠️ Koi account add nahi hai! Pehle Add Account karein.")
        return ConversationHandler.END

    used_accounts = data["accounts"][:min(acc_count, total_db_accs)]
    target = context.user_data.get("target")
    desc = context.user_data.get("desc")
    
    msg = await update.message.reply_text(
        f"⏳ *{r_type} Reports Shuru...*\n\n"
        f"📦 Total: `{rep_count}`\n"
        f"👥 Accounts: `{len(used_accounts)}`\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "✅ Success: `0`\n"
        "❌ Failed: `0`\n"
        "📊 Progress: `0%`",
        parse_mode="Markdown"
    )

    sent, failed = 0, 0
    start_t = datetime.now()

    for i in range(rep_count):
        acc = used_accounts[i % len(used_accounts)]
        current = i + 1
        
        try:
            client = TelegramClient(acc["session_file"], config.API_ID, config.API_HASH)
            await client.connect()
            if not await client.is_user_authorized():
                raise Exception("Session expired")

            # Entity Resolve & Report
            entity = await client.get_entity(target)
            msgs = await client.get_messages(entity, limit=1)
            msg_id = msgs[0].id if msgs else 1
            
            # Real Telegram Report API
            await client(functions.messages.ReportRequest(
                peer=entity,
                id=[msg_id],
                reason=types.InputReportReasonOther(),
                message=desc
            ))
            await client.disconnect()
            
            sent += 1
            data["reports"].append({"target": target, "type": r_type, "time": str(datetime.now()), "status": "sent"})
        except Exception as e:
            failed += 1
            print(f"Fail: {e}")

        # Progress Update
        if current % 5 == 0 or current == rep_count or current == 1:
            pct = int((current / rep_count) * 100)
            bar = "█" * (pct // 10) + "░" * (10 - pct // 10)
            try:
                await msg.edit_text(
                    f"⏳ *{r_type} Reports...*\n\n"
                    f"✅ Success: `{sent}`\n"
                    f"❌ Failed: `{failed}`\n"
                    f"📊 `{current}/{rep_count}` ({pct}%)\n"
                    f"[{bar}]",
                    parse_mode="Markdown"
                )
            except: pass
            
        await asyncio.sleep(1) # Rate limit protection

    save_data(data)
    await msg.edit_text(
        f"✅ *{r_type} Report Complete!*\n\n"
        f"📦 Total: `{rep_count}`\n"
        f"✅ Success: `{sent}`\n"
        f"❌ Failed: `{failed}`",
        parse_mode="Markdown"
    )
    return ConversationHandler.END

# ═══════════════════════════════════════════════════════════
#  🔙 CANCEL
# ═══════════════════════════════════════════════════════════
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ Cancelled.")
    context.user_data.clear()
    return ConversationHandler.END

# ═══════════════════════════════════════════════════════════
#  🚀 MAIN
# ═══════════════════════════════════════════════════════════
def main():
    app = Application.builder().token(config.BOT_TOKEN).build()

    # Add Account
    add_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(add_account_start, pattern="^add_account$")],
        states={
            ADD_PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_phone)],
            ADD_OTP: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_otp)],
            ADD_2FA: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_2fa)],
            ADD_USERNAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_username)],
            ADD_CHANNEL: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_channel)],
            ADD_ACCOUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_account_name)],
            ADD_ACC_USERID: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_acc_userid)],
            ADD_CHANNEL_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_channel_id)],
        }, fallbacks=[CommandHandler("cancel", cancel)]
    )

    # Report Channel
    rep_ch = ConversationHandler(
        entry_points=[CallbackQueryHandler(rep_ch_start, pattern="^rep_channel$")],
        states={
            REP_CH_LINK: [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_ch_link)],
            REP_CH_TARGET: [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_ch_target)],
            REP_CH_DESC: [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_ch_desc)],
            REP_CH_ACC_COUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_ch_acc_count)],
            REP_CH_REP_COUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_ch_rep_count)],
        }, fallbacks=[CommandHandler("cancel", cancel)]
    )

    # Report Account
    rep_ac = ConversationHandler(
        entry_points=[CallbackQueryHandler(rep_ac_start, pattern="^rep_account$")],
        states={
            REP_AC_TARGET: [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_ac_target)],
            REP_AC_USER: [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_ac_user)],
            REP_AC_DESC: [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_ac_desc)],
            REP_AC_ACC_COUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_ac_acc_count)],
            REP_AC_REP_COUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_ac_rep_count)],
        }, fallbacks=[CommandHandler("cancel", cancel)]
    )

    # Report Bot
    rep_bot = ConversationHandler(
        entry_points=[CallbackQueryHandler(rep_bot_start, pattern="^rep_bot$")],
        states={
            REP_BOT_TARGET: [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_bot_target)],
            REP_BOT_USER: [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_bot_user)],
            REP_BOT_DESC: [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_bot_desc)],
            REP_BOT_ACC_COUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_bot_acc_count)],
            REP_BOT_REP_COUNT: [MessageHandler(filters.TEXT & ~filters.COMMAND, rep_bot_rep_count)],
        }, fallbacks=[CommandHandler("cancel", cancel)]
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(add_conv)
    app.add_handler(rep_ch)
    app.add_handler(rep_ac)
    app.add_handler(rep_bot)

    print("🤖 Bot Started Successfully...")
    app.run_polling()

if __name__ == "__main__":
    main()