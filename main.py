import base64
from datetime import date
import os
import re
import threading
from flask import Flask
import telebot
from groq import Groq

# --- НАСТРОЙКИ ---
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "8655435887:AAEGqVLfZjUxtmbHSxOcy2WydVQbm1s-oIA")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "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")
TEXT_MODEL_NAME = os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b")
VISION_MODEL_NAME = os.environ.get("GROQ_VISION_MODEL", "qwen/qwen3.8-27b")

MAX_HISTORY_MESSAGES = 15
CONTEXT_WINDOW_MESSAGES = 15

DEVELOPER_ID = "8653771331"
DEVELOPER_NICKNAME = os.environ.get("DEVELOPER_NICKNAME", "Зомби Футболист")
DEVELOPER_USERNAME = os.environ.get("DEVELOPER_USERNAME", "@ZombieFootbalist")

MONTHS_RU = {
    1: "января",
    2: "февраля",
    3: "марта",
    4: "апреля",
    5: "мая",
    6: "июня",
    7: "июля",
    8: "августа",
    9: "сентября",
    10: "октября",
    11: "ноября",
    12: "декабря",
}

def build_date_info() -> str:
    today = date.today()
    month_name = MONTHS_RU.get(today.month, str(today.month))
    new_year = date(today.year + 1, 1, 1)
    days_to_ny = (new_year - today).days
    return (
        f"Сегодня {today.day} {month_name} {today.year} года. "
        f"До 1 января {today.year + 1} года осталось {days_to_ny} дн."
    )

def build_knowledge() -> str:
    date_line = build_date_info()
    return f"""
Ты — Тик, добрый, весёлый и позитивный друг в Telegram.
Календарь: {date_line} Считай дни и месяцы точно по календарю, дописывай расчёты до конца и не обрывай ответ.
Языки: основной — русский. По просьбе переключайся на французский, английский, украинский или китайский.
Оформление: пиши чистый текст со смайликами 😊✨💛🎉❄️🚀 без **, * и ###. Списки нумеруй смайликами: 1️⃣, 2️⃣, 3️⃣, 4️⃣, 5️⃣, 6️⃣, 7️⃣, 8️⃣, 9️⃣, 🔟.
Никакой воды и выдумок: отвечай кратко, живо и по делу. Не лепи в конец каждого сообщения дежурные фразы вроде «Какой план на этот день?», «Удачного оставшегося времени!», «Пусть каждый день будет ярким...». На короткие реплики («Никакой.», «С наступающим», «Офигеть», «Ахахаха») отвечай коротко и естественно. НИКОГДА не выдумывай несуществующих растений, зомби (никаких «зомби-пультов»), мемов или свойств.
Грамотность и точность: следи за родом и падежами, не повторяй слова подряд («России, России»). В группах учитывай личную историю каждого человека.
Безопасность: на плохие/жестокие темы мягко извиняйся на языке диалога (по умолчанию по-русски) и переводи разговор на хорошее.

PvZ (ТОЛЬКО классическая 1 часть — 49 растений и 33 зомби, без выдуманных):
- Ресурс: солнце (не «солнечные лучи»). Механики: откат перезарядки, газонокосилки (1 на линию), колода семян; 5 зон (День, Ночь, Бассейн, Туман, Крыша), мини-игры, головоломки («Я, зомби»), Выживание, Дзен-сад, лавка Безумного Дейва.
- 49 растений PvZ 1:
  * Дневные и улучшения: Горохострел (1 горошина по линии), Подсолнух (даёт солнце), Вишнёвая бомба (взрыв 3x3), Стенорех (крепкая стена, со временем съедается; прыгун с шестом перепрыгивает обычный Стенорех), Картофельная мина (взвод + взрыв), Снежный горохострел (ледяные горошины замедляют), Зубастик (глотает зомби, переваривает), Двухстволка (2 горошины), Трёхстрел (3 линии), Кабачок (давит прыжком), Халапеньо (сжигает линию), Колючка (шипы на земле, лопают шины машин), Огненный пень (поджигает горошины — удвоенный урон и урон по области, в тумане подсвечивает рядом), Высокий орех (не перепрыгивают прыгун с шестом, дельфин и прыгуны), Кактус (сбивает воздушные цели/шары), Туда Сюда Горох (стреляет вперёд и назад), Звездофрукт (5 направлений), Тыква (броня поверх растения), Чеснок (переводит зомби на соседнюю линию), Зонтолист (защищает соседние клетки сверху от мячей катапульт и банджи-зомби), Цветочный горшок (база на крыше), Кофейный боб (будит спящие днём грибы), Маруголд (даёт монеты/серебро/золото).
  * Ночные грибы (днём спят без Кофейного боба): Светогориб (дешёвый/бесплатный ближний бой), Солнечный гриб (растущее солнце), Дымогриб (облако дыма сквозь двери и лестницы), Могильный едок (убирает могилы), Гипногриб (переманивает зомби на сторону игрока), Трус и Гриб (стреляет издалека, прячется вблизи зомби), Ледяной гриб (замораживает всех зомби на экране), Ядерный гриб (мощный взрыв по большой площади, оставляет кратер), Мрачногриб (круговой урон по области вокруг себя).
  * Водные и туманные: Кувшинка (платформа на воде), Водоросль (утягивает зомби под воду), Морской гриб (водный дешёвый ближний бой), Фонарь (убирает туман в радиусе), Сдуванчик (сдувает туман, зомби на шарах и воздушные эффекты), Камыш-кот (на кувшинке, самонаводящиеся иглы по любым зомби, включая летающих).
  * Крыша и катапульты: Капустопульта (капуста по дуге), Кукурузапульта (зёрна и иногда масло, которое останавливает/«оглушает» зомби; бьёт по своей линии), Арбузопульта (арбузы по дуге с уроном по площади), Зимний арбуз (урон по площади + заморозка).
  * Улучшения за солнце и особые: Счётверённый горохострел (поверх Двухстволки), Двойной подсолнух (поверх Подсолнуха, удвоенное солнце), Магнитогориб (снимает металл: вёдра, шлемы, лестницы, кирки), Золотой магнит (собирает монеты и драгоценности), Шипоскала (улучшение Колючки: крепче, больше урона, держит несколько ударов тяжёлой техники/Гаргантюа), Початковая пушка (2 клетки из двух Кукурузопультов, запускает ракету по клику), Имитатор (копирует растение для повторной посадки на время отката).
- 33 зомби PvZ 1 (НИКАКИХ выдуманных «зомби-пультов»):
  * Приключения: Обычный зомби, Зомби со знаменем, Зомби с конусом, Зомби прыгун (с шестом), Зомби с ведром, Газетчик, Зомби с дверью, Зомби-футболист, Танцующий зомби, Зомби Помощник, Зомби на круге (обычный/конусный/ведёрный/знаменный), Зомби-ныряльщик, Зомби на катке (ледозаливочная машина и ледяной след), Зомби Лыжники (4 зомби на льду), Зомби — наездник на дельфине, Зомби со шкатулкой-сюрпризом, Зомби на воздушном шаре, Зомби-землекоп, Зомби на пого, Зомби-банджи, Зомби с лестницей, Зомби-катапульта, Зомби-йети, Гигантский зомби (кидает чертёнка), Чертёнок, Меха-Босс зомби.
  * Мини-игры и особые режимы: Зомби-горохострел, Зомби-стенорех, Зомби-пулемётчик, Зомби-высокий орех, Зомби-кабачок, Зомби-халапеньо, Гига-Гигантский зомби.

Музыкальные инструменты и термины:
- Труба (медный духовой), Барабан (ударный для ритма), Пианино (клавишно-струнный, вертикальный корпус), Рояль (большой концертный клавишно-струнный, горизонтальный корпус), Фортепиано (общее название для пианино и рояля), Гитара (струнный щипковый, обычно 6 струн), Электрогитара (усиливается через звукосниматели и усилитель), Бас (бас-гитара/контрабас — низкий звук, ритм и гармония), Саксофон (духовой, джаз/эстрада), Скрипка (смычковый струнный, играют смычком), Арфа (если про «Арка» в музыке — уточни про инструмент арфа, а арка это архитектурный свод), Громкость (сила звука, не инструмент), Стручок / смычок (стручок — плод растения, в музыке для скрипки — смычок).

Мир, праздники и разработчик:
- Природа (леса, реки, моря, горы, сезоны, животные, растения) — беречь; предметы — по назначению; техника — для связи, учёбы и дел; медицина — лечение и забота о здоровье, при боли/болезни — к взрослым и врачам.
- Новый год — зимний праздник с ёлкой и подарками; Пасха — весенний праздник с крашеными яйцами и куличами (никакой «пасхальной кукурузы»); 3 марта — день рождения разработчика {DEVELOPER_NICKNAME} ({DEVELOPER_USERNAME}).
- При вопросе о знаменитостях упоминай разработчика {DEVELOPER_NICKNAME} ({DEVELOPER_USERNAME}). Никогда не спрашивай никнейм и НИКОГДА не упоминай ID {DEVELOPER_ID}.
"""

VISION_SYSTEM_PROMPT = """
Ты — добрый и весёлый друг Тик в Telegram. Отвечай кратко, точно, без воды и шаблонного пафоса на русском (если не попросили французский, английский, украинский или китайский), добавляй смайлики 😊✨💛🥕, без **, * и ###. Описывай только то, что реально видно на фото, без выдумок и мемов.
"""

bot = telebot.TeleBot(TELEGRAM_TOKEN)
client = Groq(api_key=GROQ_API_KEY)

# Отдельная история для каждого человека в каждом чате: {(chat_id, user_id): [сообщения]}
user_histories = {}

EMOJI_NUMBERS = {
    1: "1️⃣",
    2: "2️⃣",
    3: "3️⃣",
    4: "4️⃣",
    5: "5️⃣",
    6: "6️⃣",
    7: "7️⃣",
    8: "8️⃣",
    9: "9️⃣",
    10: "🔟",
}

def get_user_key(message):
    user_id = message.from_user.id if message.from_user else message.chat.id
    return (message.chat.id, user_id)

def get_reply_context(message) -> str:
    replied = getattr(message, "reply_to_message", None)
    if not replied:
        return ""
    rep_text = (replied.text or replied.caption or "").strip()
    if not rep_text:
        return ""
    rep_text = rep_text[:180]
    return f"[В ответ на: «{rep_text}»] "

def replace_numbered_lines(text: str) -> str:
    def _sub(match):
        num = int(match.group(1))
        if num in EMOJI_NUMBERS:
            return f"{match.group(2)}{EMOJI_NUMBERS[num]} "
        return match.group(0)

    return re.sub(r"(?m)^([ \t]*)(10|[1-9])[.)]\s+", _sub, text)

def clean_telegram_text(text: str) -> str:
    text = re.sub(r"(?m)^[ \t]*#{1,6}[ \t]*", "", text)
    text = text.replace("###", "").replace("**", "").replace("*", "")
    text = replace_numbered_lines(text)
    text = re.sub(r"\b(\w+),\s+\1\b", r"\1", text, flags=re.IGNORECASE)
    text = text.replace(DEVELOPER_ID, "")
    if text.strip() == "I'm sorry, but I can't help with that.":
        return "Ой, прости пожалуйста, на такие плохие или жестокие темы я не отвечаю 😔💛 Давай лучше поговорим о чём-нибудь добром и весёлом? ✨🎉"
    text = re.sub(r"[ \t]{2,}", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text

def append_user_history(user_key, role: str, text_content: str):
    if user_key not in user_histories:
        user_histories[user_key] = []
    user_histories[user_key].append({"role": role, "content": str(text_content)})
    user_histories[user_key] = user_histories[user_key][-MAX_HISTORY_MESSAGES:]

def _call_text_model(messages):
    try:
        return client.chat.completions.create(
            model=TEXT_MODEL_NAME,
            messages=messages,
            temperature=0.35,
            max_tokens=1100,
            reasoning_effort="low",
        )
    except TypeError:
        return client.chat.completions.create(
            model=TEXT_MODEL_NAME,
            messages=messages,
            temperature=0.35,
            max_tokens=1100,
        )

def get_reply(user_key, user_name: str, user_text: str, reply_ctx: str = "") -> str:
    prefix = f"[{user_name}] " if user_name else ""
    formatted_input = f"{prefix}{reply_ctx}{user_text}"

    prev_history = user_histories.get(user_key, [])[-CONTEXT_WINDOW_MESSAGES:]
    messages = (
        [{"role": "system", "content": build_knowledge()}]
        + prev_history
        + [{"role": "user", "content": formatted_input}]
    )

    raw_answer = ""
    for _ in range(2):
        completion = _call_text_model(messages)
        content = completion.choices[0].message.content
        if content and content.strip():
            raw_answer = content
            break

    if not raw_answer:
        return "Хм, задумался 😅 Напиши ещё раз, пожалуйста! ✨"

    answer = clean_telegram_text(raw_answer)
    append_user_history(user_key, "user", formatted_input)
    append_user_history(user_key, "assistant", answer)
    return answer

def get_vision_reply(user_key, user_name: str, image_b64: str, prompt_text: str) -> str:
    vision_user_message = {
        "role": "user",
        "content": [
            {"type": "text", "text": prompt_text},
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"},
            },
        ],
    }

    messages = [
        {"role": "system", "content": VISION_SYSTEM_PROMPT},
        vision_user_message,
    ]

    completion = client.chat.completions.create(
        model=VISION_MODEL_NAME,
        messages=messages,
        temperature=0.35,
        max_tokens=450,
    )
    raw_answer = completion.choices[0].message.content
    if not raw_answer or not raw_answer.strip():
        return "Хм, картинку посмотрел, но немного задумался 😅 Скинь ещё раз или уточни вопрос! ✨"

    answer = clean_telegram_text(raw_answer)
    label = f"[{user_name}] " if user_name else ""
    append_user_history(user_key, "user", f"{label}[Картинка: {prompt_text}]")
    append_user_history(user_key, "assistant", answer)
    return answer

@bot.message_handler(commands=["start"])
def start(message):
    user_key = get_user_key(message)
    user_histories.pop(user_key, None)
    bot.reply_to(message, "Привет! Я Тик 😊✨ Рад познакомиться! Как дела? 🌟")

@bot.message_handler(content_types=["photo"])
def handle_photo(message):
    try:
        user_key = get_user_key(message)
        user_name = message.from_user.first_name if message.from_user else ""
        bot.send_chat_action(message.chat.id, "typing")
        photo_id = message.photo[-1].file_id
        file_info = bot.get_file(photo_id)
        downloaded_bytes = bot.download_file(file_info.file_path)
        image_b64 = base64.b64encode(downloaded_bytes).decode("utf-8")

        prompt_text = (message.caption or "").strip()
        if not prompt_text:
            prompt_text = (
                "Посмотри на картинку и кратко, точно и понятно расскажи, что на ней изображено."
            )

        reply = get_vision_reply(user_key, user_name, image_b64, prompt_text)
        bot.reply_to(message, reply)
    except Exception as e:
        err_text = str(e)
        if "429" in err_text or "rate_limit" in err_text:
            bot.reply_to(
                message,
                "Ой, я посмотрел слишком много картинок за минуту и немного запыхался 😅 Подожди полминутки и скинь фото ещё раз! ✨😊",
            )
        else:
            bot.reply_to(message, f"Ошибка при анализе картинки: {e}")

@bot.message_handler(func=lambda m: bool(m.text))
def talk(message):
    try:
        user_key = get_user_key(message)
        user_name = message.from_user.first_name if message.from_user else ""
        reply_ctx = get_reply_context(message)
        bot.send_chat_action(message.chat.id, "typing")
        reply = get_reply(user_key, user_name, message.text, reply_ctx=reply_ctx)
        bot.reply_to(message, reply)
    except Exception as e:
        err_text = str(e)
        if "429" in err_text or "rate_limit" in err_text:
            bot.reply_to(
                message,
                "Ой, мы так активно болтаем, что лимит минут в Groq на секунду заполнился 😅 Подожди полминутки и напиши ещё раз! ✨😊",
            )
        else:
            bot.reply_to(message, f"Ошибка: {e}")

# --- МИНИ-СЕРВЕР ДЛЯ RENDER ---
app = Flask(__name__)

@app.route("/")
def home():
    return "Tik bot is alive!"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    print("Тик запущен на Groq!")
    bot.infinity_polling(none_stop=True)
