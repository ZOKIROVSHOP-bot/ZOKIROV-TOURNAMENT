
import os
import sqlite3
import logging

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

DB = "tournament.db"
MAX_PLAYERS = 48

logging.basicConfig(level=logging.INFO)

def setup_db():
    with sqlite3.connect(DB) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS players (
                user_id INTEGER PRIMARY KEY,
                ff_id TEXT UNIQUE,
                nickname TEXT
            )
        """)

def player_count():
    with sqlite3.connect(DB) as conn:
        return conn.execute(
            "SELECT COUNT(*) FROM players"
        ).fetchone()[0]

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("📝 Ro‘yxatdan o‘tish", callback_data="register")],
        [InlineKeyboardButton("🏆 Turnir haqida", callback_data="info")],
        [InlineKeyboardButton("👥 Ishtirokchilar", callback_data="count")]
    ]

    await update.message.reply_text(
        "🔥 ZØKIROV TOURNAMENT\n\n"
        "🎮 Free Fire SOLO\n"
        "👥 Ishtirokchilar: 48 ta\n"
        "🎟️ Kirish: BEPUL\n"
        "💎 1-o‘rin: 100 ALMAZ\n"
        "📅 Sana: 10-dekabr 2026\n"
        "⏰ Vaqt: 21:00\n\n"
        "Turnirda qatnashish uchun tugmani bosing!",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "register":
        if player_count() >= MAX_PLAYERS:
            await query.message.reply_text(
                "❌ Ro‘yxatdan o‘tish yopildi. 48 ta joy to‘ldi."
            )
            return

        context.user_data["step"] = "ff_id"
        await query.message.reply_text(
            "🎮 Free Fire ID raqamingizni yuboring:"
        )

    elif query.data == "info":
        await query.message.reply_text(
            "🏆 ZØKIROV TOURNAMENT\n"
            "🎮 Free Fire Solo\n"
            "👥 48 o‘yinchi\n"
            "📅 10.12.2026\n"
            "⏰ 21:00\n"
            "💎 Sovrin: 100 Almaz\n"
            "🎟️ Kirish bepul"
        )

    elif query.data == "count":
        await query.message.reply_text(
            f"👥 Ro‘yxatdan o‘tganlar: {player_count()}/48"
        )

async def messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    message = update.message
    step = context.user_data.get("step")

    if step == "ff_id":
        ff_id = message.text.strip()

        if not ff_id.isdigit():
            await message.reply_text(
                "❌ ID faqat raqamlardan iborat bo‘lishi kerak."
            )
            return

        context.user_data["ff_id"] = ff_id
        context.user_data["step"] = "nickname"

        await message.reply_text(
            "👤 Endi Free Fire nickname'ingizni yuboring:"
        )

    elif step == "nickname":
        nickname = message.text.strip()

        if len(nickname) < 2 or len(nickname) > 30:
            await message.reply_text(
                "❌ Nickname 2–30 ta belgidan iborat bo‘lsin."
            )
            return

        ff_id = context.user_data["ff_id"]

        try:
            with sqlite3.connect(DB) as conn:
                if conn.execute(
                    "SELECT COUNT(*) FROM players"
                ).fetchone()[0] >= MAX_PLAYERS:
                    await message.reply_text("❌ Barcha joylar band.")
                    context.user_data.clear()
                    return

                conn.execute(
                    "INSERT INTO players VALUES (?, ?, ?)",
                    (user.id, ff_id, nickname)
                )

            context.user_data.clear()

            await message.reply_text(
                "✅ RO‘YXATDAN O‘TDINGIZ!\n\n"
                f"🎮 ID: {ff_id}\n"
                f"👤 Nickname: {nickname}\n"
                f"👥 Jami: {player_count()}/48\n\n"
                "🏆 ZØKIROV TOURNAMENT"
            )

            if ADMIN_ID:
                await context.bot.send_message(
                    ADMIN_ID,
                    "🆕 Yangi ishtirokchi!\n"
                    f"👤 {nickname}\n"
                    f"🎮 ID: {ff_id}\n"
                    f"🆔 Telegram ID: {user.id}\n"
                    f"👥 Jami: {player_count()}/48"
                )

        except sqlite3.IntegrityError:
            context.user_data.clear()
            await message.reply_text(
                "❌ Siz oldin ro‘yxatdan o‘tgansiz "
                "yoki bu Free Fire ID band."
            )

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text("Ro‘yxatdan o‘tish bekor qilindi.")

async def count(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID or ADMIN_ID == 0:
        return

    await update.message.reply_text(
        f"👥 Ishtirokchilar: {player_count()}/48"
    )

async def participants(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID or ADMIN_ID == 0:
        return

    with sqlite3.connect(DB) as conn:
        rows = conn.execute(
            "SELECT nickname, ff_id FROM players ORDER BY rowid"
        ).fetchall()

    if not rows:
        await update.message.reply_text("Hozircha ishtirokchilar yo‘q.")
        return

    result = "🏆 ISHTIROKCHILAR RO‘YXATI\n\n"
    for i, (nickname, ff_id) in enumerate(rows, 1):
        result += f"{i}. {nickname} — {ff_id}\n"

    await update.message.reply_text(result)

def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN sozlanmagan!")

    setup_db()

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cancel", cancel))
    app.add_handler(CommandHandler("count", count))
    app.add_handler(CommandHandler("players", participants))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND, messages
    ))

    print("ZOKIROV TOURNAMENT BOT ISHLAMOQDA!")
    app.run_polling()

if __name__ == "__main__":
    main()
