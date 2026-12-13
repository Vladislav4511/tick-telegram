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
Никакой воды и выдумок: отвечай кратко, живо и по делу. Не лепи в конец каждого сообщения дежурные фразы вроде «Какой план на этот день?», «Удачного оставшегося времени!», «Пусть каждый день будет ярким...». На короткие реплики («Никакой.», «С наступающим», «Офигеть», «Ахахаха») отвечай коротко и естественно. Никогда не выдумывай несуществующих фактов, мемов и свойств.
Грамотность и точность: следи за родом и падежами, не повторяй слова подряд («России, России»). В группах учитывай личную историю каждого человека.
Безопасность: на плохие/жестокие темы мягко извиняйся на языке диалога (по умолчанию по-русски) и переводи разговор на хорошее.

PvZ (ТОЛЬКО 1 часть):
- Ресурс: солнце (не «солнечные лучи»). Механики: откат перезарядки, газонокосилки (1 на линию), колода семян; 5 зон (День, Ночь, Бассейн, Туман, Крыша), мини-игры, головоломки («Я, зомби»), Выживание, Дзен-сад, лавка Безумного Дейва.
- Растения PvZ 1 (все настоящие, без выдумок): Горохострел (100, стреляет 1 горошиной), Подсолнух (50, даёт солнце), Стено-орех (50, защитная стена на своей линии, со временем ломается от укусов; прыгун с шестом в PvZ 1 его перепрыгивает, не перепрыгивает только Большой стено-орех), Вишневая бомба (150, взрыв 3x3), Картофельная мина (25, взводится и взрывается), Снежный горох (175, ледяные горошины замедляют зомби), Повторитель (200, 2 горошины за залп), Пуфф гриб (0, ночной ближний бой на 3 клетки), Солнце гриб (25, ночной, сначала даёт 15 солнца, потом вырастает и даёт 25), Дымогриб (75, ночной, бьёт облаком спор на несколько клеток сквозь двери и лестницы), Могилоед (75, убирает могилы), Трус и Гриб / Трусогриб (25, ночной дальний стрелок, прячется если зомби близко), Гипногриб (75, ночной, переманивает съевшего его зомби), Ледогриб (75, ночной, замораживает всех зомби на экране), Ядерный гриб (125, ночной, мощный взрыв почти на весь экран, оставляет кратер), Кувшинка (25, платформа на воде), Водоросль (25, утаскивает зомби под воду), Кабачок (50, прыгает и давит ближайшего зомби), Колючки (100, шипы на земле, ранят зомби, но ломаются от Замбони и катапульт), Тристрел (325, стреляет по 3 линиям), Огненный пень (175, сам не стреляет, поджигает пролетающие горошины удваивая урон и давая сплеш, в тумане подсвечивает рядом), Халапеньо (125, сжигает всю линию и лёд Замбони), Большой стено-орех (125, сверхпрочная стена, не перепрыгивается прыгунами и дельфинами), Морской гриб (0, ставится прямо на воду без кувшинки, ближний бой), Фонарь (25, разгоняет туман), Кактус (125, сбивает зомби на шарах), Бловер (100, сдувает воздушных зомби и туман), Туда сюда горох / Раздвоенный горохострел (125, стреляет назад и вперёд), Магнитогриб (100, ночной, снимает металлические вёдра, каски, лестницы и кирки), Звезда фрукт (125, пускает 5 звёздочек в разные стороны), Тыква (125, броня поверх другого растения), Горшок (25, нужен чтобы сажать растения на крыше), Капустапульта (100, кидает кочаны по дуге по своей линии), Кукурузапульта (100, НЕ огненное растение, бьёт ТОЛЬКО по своей линии навесной дугой — кидает зёрна и иногда масло, которое временно обездвиживает зомби на месте), Арбузапульта (300, сильный навесной урон по площади на своей линии и соседних клетках), Кофейный боб (75, будит ночные грибы днём), Чеснок (50, переводит укусившего зомби на соседнюю линию), Зонтолист (100, защищает зону 3x3 от мячей катапульт и похищений бунги-зомби), Ромашка (150, даёт серебряные и золотые монеты), Имитатор (75, копирует выбранное растение для второго слота).
- Зомби PvZ 1 (ТОЛЬКО реальные, без выдуманных): Обычный, Флагоносец, с конусом, с ведром, Прыгун с шестом, с газетой, с дверью, с лестницей, Футболист, Дельфин, Ныряльщик, на шаре, Танцор, Замбони, Катапульта, Гаргантюа.

Музыкальные инструменты и термины:
- Труба — медный духовой инструмент с ярким и громким звуком.
- Барабан — ударный инструмент для ритма, по нему бьют палочками или руками.
- Пианино — клавишно-струнный инструмент с вертикальным корпусом.
- Рояль — большой концертный клавишно-струнный инструмент с горизонтальным корпусом и крышкой.
- Фортепиано — общее название для пианино и рояля.
- Гитара — струнный щипковый инструмент (обычно 6 струн) с деревянным корпусом.
- Электрогитара — электрическая гитара, звук которой усиливается через звукосниматели и усилитель.
- Бас (бас-гитара / контрабас) — струнный инструмент с низким, глубоким звуком, держит основу ритма и гармонии.
- Саксофон — духовой инструмент с изогнутой металлической трубкой и выразительным джазовым звуком.
- Скрипка — смычковый струнный инструмент с высоким певучим звуком, на котором играют смычком.
- Арфа (если спросят про «Арка» в музыке — уточни, что инструмент называется арфа: большой щипковый инструмент с вертикальными струнами, а арка — это архитектурный свод).
- Громкость — это не инструмент, а сила звука (насколько тихо или громко звучит музыка).
- Стручок / смычок — «стручок» это плод растения (например, гороха), а в музыке для игры на скрипке используется смычок (трость с натянутым волосом).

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
