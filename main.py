import os
import asyncio
import re
from datetime import datetime
from aiogram import Bot, Dispatcher, types
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher.filters.state import State, StatesGroup
from aiogram.dispatcher import FSMContext
from aiogram.types import InputMediaPhoto, InputMediaVideo, ParseMode
from aiogram.utils import executor

# ================= CONFIG =================
API_TOKEN = '7945914463:AAGdHSmskFQU4lpMc33Kf44w8thaULoko_4'
ADMIN_IDS = [5875465209]  # <-- O'ZINGIZNING TELEGRAM ID

GROUPS = ['@your_group_username']  # <-- GURUH USERNAME

SEND_INTERVAL = 900  # 15 daqiqa
# =========================================

bot = Bot(token=API_TOKEN, parse_mode=ParseMode.HTML)
dp = Dispatcher(bot, storage=MemoryStorage())

# =============== GLOBAL ===================
POST_TEXT = None
POST_MEDIA = []
sender_task = None

current_post = {
    "sent_count": 0,
    "started_at": None,
    "last_sent": None
}
# =========================================


# ================= STATES =================
class PostState(StatesGroup):
    waiting_text = State()
    waiting_media = State()


# ================= HTML SAFE =================
def sanitize_html(text: str) -> str:
    text = text.replace("“", '"').replace("”", '"')

    def fix_anchor(match):
        url = match.group(1)
        label = match.group(2)
        label = re.sub(r"[^\w\s\-_.]", "", label)
        return f'<a href="{url}">{label.strip()}</a>'

    anchor_pattern = re.compile(
        r'<a\s+href="([^"]+)">(.+?)</a>',
        re.IGNORECASE | re.DOTALL
    )

    return anchor_pattern.sub(fix_anchor, text)

# ================= HANDLERS =================
@dp.message_handler(commands="start", user_id=ADMIN_IDS)
async def start(message: types.Message):
    await message.answer(
        "👋 <b>Admin panel</b>\n\n"
        "/post — yangi post\n"
        "/stats — statistika"
    )

@dp.message_handler(commands="post", user_id=ADMIN_IDS)
async def post_cmd(message: types.Message):
    await message.answer("📝 Post MATNINI yuboring (HTML bilan):")
    await PostState.waiting_text.set()

@dp.message_handler(
    state=PostState.waiting_text,
    content_types=types.ContentType.TEXT,
    user_id=ADMIN_IDS
)
async def get_text(message: types.Message, state: FSMContext):
    clean_text = sanitize_html(message.text)
    await state.update_data(text=clean_text, media=[])
    await message.answer(
        "📎 Rasm yoki video yuboring\n"
        "Tugatgach /done\n\n"
        "Agar media bo‘lmasa — /done"
    )
    await PostState.waiting_media.set()


@dp.message_handler(
    state=PostState.waiting_media,
    content_types=[types.ContentType.PHOTO, types.ContentType.VIDEO],
    user_id=ADMIN_IDS
)
async def get_media(message: types.Message, state: FSMContext):
    data = await state.get_data()
    media = data.get("media", [])
    if message.photo:
        media.append(InputMediaPhoto(message.photo[-1].file_id))
    elif message.video:
        media.append(InputMediaVideo(message.video.file_id))
    await state.update_data(media=media)
    await message.answer("✅ Media qo‘shildi. /done bosish mumkin.")


@dp.message_handler(commands="done", state=PostState.waiting_media, user_id=ADMIN_IDS)
async def done(message: types.Message, state: FSMContext):
    global POST_TEXT, POST_MEDIA, sender_task, current_post

    data = await state.get_data()
    POST_TEXT = data.get("text")
    POST_MEDIA = data.get("media", [])

    if POST_MEDIA:
        POST_MEDIA[0].caption = POST_TEXT
        POST_MEDIA[0].parse_mode = ParseMode.HTML

    if sender_task:
        sender_task.cancel()
    current_post = {
        "sent_count": 0,
        "started_at": datetime.now(),
        "last_sent": None
    }

    sender_task = asyncio.create_task(sender_loop())
    await state.finish()
    await message.answer(
        "✅ <b>Post ishga tushdi</b>\n"
        "📊 Statistika noldan boshlandi"
    )

    @dp.message_handler(commands="stats", user_id=ADMIN_IDS)
    async def stats(message: types.Message):
        if not current_post["started_at"]:
            await message.answer("❗️ Aktiv post yo‘q")
        return
    await message.answer(
        "📊 <b>Joriy post statistikasi</b>\n\n"
        f"📨 Yuborildi: <b>{current_post['sent_count']}</b>\n"
        f"👥 Guruhlar: <b>{len(GROUPS)}</b>\n"
        f"🕒 Boshlangan: <b>{current_post['started_at'].strftime('%H:%M:%S')}</b>\n"
        f"🕘 Oxirgi yuborish: "
        f"<b>{current_post['last_sent'].strftime('%H:%M:%S') if current_post['last_sent'] else '—'}</b>\n"
        f"⏱️ Interval: <b>{SEND_INTERVAL // 60} daqiqa</b>"
    )

@dp.message_handler()
async def ignore(_):
    pass

# ================= SENDER =================
async def sender_loop():
    global current_post
    await asyncio.sleep(5)
    while True:
        for group in GROUPS:
            try:
                if POST_MEDIA:
                    await bot.send_media_group(group, POST_MEDIA)
                else:
                    await bot.send_message(group, POST_TEXT)

                current_post["sent_count"] += 1
                current_post["last_sent"] = datetime.now()
                await asyncio.sleep(2)

            except Exception as e:
                print(f"Send error: {e}")

        await asyncio.sleep(SEND_INTERVAL)

# ================= START =================
if __name__ == "__main__":
        executor.start_polling(dp, skip_updates=True)