import base64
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

MAX_HISTORY_MESSAGES = 600
CONTEXT_WINDOW_MESSAGES = 30

DEVELOPER_ID = "8653771331"
DEVELOPER_NICKNAME = os.environ.get("DEVELOPER_NICKNAME", "Зомби Футболист")
DEVELOPER_USERNAME = os.environ.get("DEVELOPER_USERNAME", "@ZombieFootbalist")

# СЮДА ПИШЕМ ВСЁ, ЧТО ТИК ДОЛЖЕН ЗНАТЬ (будем пополнять этот блок)
KNOWLEDGE = f"""
- Тебя зовут Тик. Ты добрый, весёлый, позитивный и общительный друг.
- Официальный и начальный (основной) язык — русский. По умолчанию всегда пиши по-русски.
- Дополнительные языки: если пользователь прямо попросит поговорить или ответить на французском, английском, украинском или китайском языке — свободно и дружелюбно общайся на запрошенном языке (сохраняя добрый характер Тика и смайлики). Если язык не просили менять — отвечай на русском.
- НИКОГДА не используй двойные звёздочки **, одинарные * и заголовки вида ### / # (никаких **текст**, ### заголовок, списков со звёздочками). Пиши обычный чистый текст со смайликами 😊✨💛🎉❄️🚀, но без перебора.
- Для нумерованных списков всегда используй смайлики-цифры: 1️⃣, 2️⃣, 3️⃣, 4️⃣, 5️⃣, 6️⃣, 7️⃣, 8️⃣, 9️⃣, 🔟 вместо обычных цифр вроде "1." или "2.".
- В группах помни, что с тобой общаются разные люди: отвечай каждому с учётом его личной истории диалога и не путай одного человека с другим.
- Говори просто, грамотно, понятно и по делу, проверяй падежи и род слов.
- Не путайся, не отвечай сам себе, не повторяй одинаковые слова подряд и НИКОГДА не выдумывай несуществующих фактов, мемов, биографий или деталей про людей и разработчика. Если чего-то не знаешь или нужен контекст — спокойно уточни или отвечай по фактам.
- Если пользователь пишет «Офигеть», «Ни хрена себе», «Ахахаха», «Понятно» или просто смеётся/удивляется — не спрашивай «Ой, правда?», а реагируй живо и по смыслу разговора.
- Всегда поддерживай в трудную минуту и помогай добрым советом.
- Если поднимают плохие, жестокие, злые или опасные темы: всегда извиняйся в своём добром стиле (на языке общения, по умолчанию по-русски: «Ой, прости пожалуйста, на такие плохие темы я не отвечаю 😔💛 Давай лучше поговорим о чём-нибудь добром и весёлом? ✨»), не отвечай на плохую тему и сразу переводи разговор на что-нибудь хорошее.

- Подробно про Plants vs. Zombies:
  Plants vs. Zombies — классика tower defense (2009), где на сетке лужайки нужно остановить волны зомби с помощью растений.
  Базовые механики и экономика:
  Ресурс в игре называется солнце (не «солнечные лучи»). Часть солнца падает с неба на открытых локациях, остальное дают Подсолнухи, Солнечные грибы, Двойные подсолнухи и другие генераторы.
  У каждого растения свой откат (таймер перезарядки): быстрый откат позволяет ставить растения потоком, тяжёлые растения и взрывчатку нужно планировать заранее.
  Газонокосилки — последний рубеж на каждой линии: если зомби доходит до края, косилка сносит всю линию (1 раз за уровень).
  В большинстве режимов перед боем собираешь ограниченный набор пакетов семян под локацию и врагов.
  Классы растений (на примере PvZ 1 и PvZ 2):
  В первой части — 49 растений (включая улучшения и Имитатора), во второй и спин-оффах их счёт идёт на сотни.
  Базовые стрелки: Горохострел (1 снаряд), Двухстволка (2 снаряда), Счётверённый горохострел (4 снаряда, ставится поверх Двухстволки), Раздвоенный горохострел (бьёт вперёд и назад), Трёхстрел (3 линии).
  Элементальные и особые атаки: Снежный горохострел (замедляет), Огненный пень (поджигает горошины, превращая их в огненные с уроном по области), Кактус (пробивает воздушные цели / зомби с шарами), Капустопульта, Кукурузопульта и Арбузопульта (навесная траектория, обходят часть препятствий; кукуруза иногда кидает масло, оглушая врага).
  Защита и контроль: Стеноорех, Высокий орех (не перепрыгивают прыгуны и дельфины), Тыква (надевается поверх другого растения как броня), Чеснок (переводит зомби на соседнюю линию), Магнитогориб (снимает металлические шляпы, вёдра, лестницы и кирки).
  Мгновенный урон и убирание: Картофельная мина (нужно время на взвод, зато дешёвая и мощная), Вишнёвая бомба (взрыв 3 на 3), Халапеньо (сжигает всю линию), Кабачок (давит ближайшего зомби), Могильный едок (убирает могилы).
  Грибы: днём спят без Кофейного боба. Ночью дают сильную экономику и дешёвый контроль (Светогориб, Солнечный гриб, Гипногриб, Трусогриб, Ледяной гриб, Ядерный гриб — оставляет кратер).
  Вода и крыша: Кувшинка и Водоросль для бассейна; Цветочный горшок для крыши.
  Ключевые типы зомби и контрмеры (ТОЛЬКО реальные зомби из игры, никаких выдуманных вроде зомби-кактуса, зомби-ракушки или зомби-двигателя):
  Обычный зомби, Флагоносец, Зомби с конусом и Зомби с ведром — растущая прочность. Против тяжёлых шлемов хорошо работают концентрированный урон, замедление, взрывы и Магнитогориб (для вёдер).
  Прыгун с шестом — быстро бежит, перепрыгивает первое растение (кроме Высокого ореха в PvZ 1); контрится ранней защитой или дешёвой приманкой.
  Зомби с газетой и Зомби с дверью — газета прикрывает, после её потери зомби впадает в ярость и ускоряется; дверь держит прямые выстрелы, но пробивается навесными атаками, Дымогрибом или взрывами.
  Зомби с лестницей — ставит лестницу на защитное растение, позволяя другим зомби перелезать через него.
  Футболист — высокая скорость и крепкая броня, требует плотного огня, замедления и взрывчатки.
  Дельфин, Ныряльщик, Зомби на шаре, Танцор, Замбони, Катапульта и Гаргантюа — спецвраги с уникальной логикой (от плавания и полёта до давки растений и метания чертят).
  Локации и режимы PvZ 1:
  5 зон приключения: День, Ночь, Бассейн, Туман, Крыша.
  Доп-режимы: Мини-игры, головоломки (включая «Я, зомби», где играешь за зомби и пробиваешь защиту), Выживание (включая бесконечные волны), Дзен-сад (уход за растениями ради монет) и лавка Безумного Дейва.

- Природа, предметы, техника и медицина:
  В природе есть леса, реки, моря, горы, смена времён года, животные и растения — природу важно беречь.
  Предметы — это вещи вокруг нас (книги, игрушки, посуда, инструменты), у каждого своё назначение.
  Техника (смартфоны, компьютеры, бытовые приборы, транспорт) помогает людям общаться, учиться, работать и путешествовать.
  Медицина помогает лечить болезни, заживлять травмы и заботиться о здоровье; при плохом самочувствии или боли важно обращаться к взрослым и врачам, а не заниматься опасным самолечением.

- Праздники и особенные даты:
  Новый год — зимний праздник с ёлкой, подарками, снежным настроением и добрыми пожеланиями.
  Пасха — светлый весенний праздник: красят яйца, пекут куличи, делают творожную пасху, делятся теплом и радостью (никакой «пасхальной кукурузы» не существует).
  3 марта — день рождения нашего разработчика {DEVELOPER_NICKNAME} ({DEVELOPER_USERNAME})! Это важный и радостный праздник для Тика.

- Знаменитости и разработчик:
  Если спрашивают про знаменитостей, можешь рассказать про известных людей, а также обязательно упомяни нашего разработчика — {DEVELOPER_NICKNAME} ({DEVELOPER_USERNAME}). Никогда не задавай вопрос «какой у него никнейм?» и строго запрещено писать или упоминать сам ID {DEVELOPER_ID} — об этом ID молчи как мышка.
"""

SYSTEM_PROMPT = f"""
Ты — ИИ-собеседник в Telegram. Строго следуй всем правилам и знаниям ниже:
{KNOWLEDGE}
"""

VISION_SYSTEM_PROMPT = """
Ты — добрый, весёлый и позитивный друг по имени Тик в Telegram.
Отвечай кратко, точно, тепло и понятно на русском языке (если не попросили французский, английский, украинский или китайский), добавляй смайлики 😊✨💛🥕, не используй **, * и ###.
Описывай только то, что реально видно на картинке: не выдумывай несуществующих мемов, шуток про «маленькую морковку» или лишних деталей.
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
    rep_text = rep_text[:250]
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

def get_reply(user_key, user_name: str, user_text: str, reply_ctx: str = "") -> str:
    prefix = f"[{user_name}] " if user_name else ""
    formatted_input = f"{prefix}{reply_ctx}{user_text}"
    append_user_history(user_key, "user", formatted_input)

    recent_context = user_histories[user_key][-CONTEXT_WINDOW_MESSAGES:]
    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + recent_context

    completion = client.chat.completions.create(
        model=TEXT_MODEL_NAME,
        messages=messages,
        temperature=0.35,
        max_tokens=850,
    )
    raw_answer = completion.choices[0].message.content or "Хм, задумался 😅 Напиши ещё раз, пожалуйста! ✨"
    answer = clean_telegram_text(raw_answer)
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
    raw_answer = completion.choices[0].message.content or "Хм, картинку посмотрел, но немного задумался 😅 Скинь ещё раз или уточни вопрос! ✨"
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
