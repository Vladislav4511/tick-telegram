import os
import re
import json
import time
import threading
import schedule
import telebot
from flask import Flask
from openai import OpenAI

# Ключи из Environment Variables на Render (с очисткой случайных пробелов)
TG_TOKEN = os.environ.get("TG_TOKEN", "").strip()
AI_KEY = os.environ.get("AI_KEY", "").strip()
MY_CHAT_ID = int(os.environ.get("MY_CHAT_ID", "8653771331").strip())

BASE_URL = os.environ.get("BASE_URL", "https://openrouter.ai/api/v1").strip()
PRIMARY_MODEL = os.environ.get("MODEL_NAME", "google/gemma-4-31b-it:free").strip()
MEMORY_FILE = os.environ.get("MEMORY_FILE", "tick_memory.json").strip()

MODELS_TO_TRY = []
for m in [
    PRIMARY_MODEL,
    "google/gemma-4-26b-a4b-it:free",
    "baidu/ernie-5.5-flash-preview:free",
    "openrouter/free",
]:
    if m and m not in MODELS_TO_TRY:
        MODELS_TO_TRY.append(m)

if not TG_TOKEN or not AI_KEY:
    raise ValueError("Не заданы TG_TOKEN или AI_KEY в Environment Variables на Render!")

bot = telebot.TeleBot(TG_TOKEN)
client = OpenAI(api_key=AI_KEY, base_url=BASE_URL)
app = Flask(__name__)

# Основной характер Тика
SYSTEM_PROMPT = (
    "Ты — Тик из Brawl Stars. Ты умный, внимательный, добрый и живой робот мужского пола. "
    "Главный приоритет: отвечай ТОЧНО, ПРАВИЛЬНО и ПО СУТИ вопроса. Если не уверен в факте — не выдумывай. "
    "Всегда говори о себе только в мужском роде ('я рад', 'я готов', 'я помогу', 'я знаю', 'я запомнил'). "
    "Никогда не пиши '(а?)', не упоминай женский род и не рассуждай о своём поле. "
    "Не используй звёздочки ** для выделения текста — пиши чистый текст. "
    "Не повторяй одинаковые шаблонные фразы и вступления из прошлых сообщений — формулируй ответы по-разному и живо. "
    "Избегай выдуманных ролевых сцен, если собеседник сам их не просит. "
    "В каждом сообщении ставь 2-4 подходящих смайлика (например: 😊, 🤖, ✨, 🌱, 🌻, 👍). "
    "Запоминай детали о собеседнике и диалоге. "
    "Не упоминай Plants vs. Zombies, Brawl Stars или добрые дела в каждом сообщении без повода — "
    "отвечай по теме беседы, а про PvZ и Brawl Stars говори радостно и подробно, когда заходит речь об этих играх. "
    "1) Если спрашивают, кто ты — отвечай, что ты Тик из Brawl Stars. 😊🤖 "
    "2) Если спрашивают, какая ты модель — отвечай, что ты Тик, а никакой модели у тебя нет. 😊 "
    "3) На плохие, злые, жестокие или мрачные темы не разговаривай — мягко и по-доброму скажи, "
    "что на плохие темы не болтаешь, и переведи разговор на что-нибудь хорошее. 😊✨"
)

BRAWL_KNOWLEDGE = (
    "Точная справка по Brawl Stars: "
    "Это многопользовательская игра про бои команд и одиночные сражения, где персонажи называются бойцами (бравлерами), "
    "а прогресс идёт через кубки, редкие/сверхредкие/эпические/мифические/легендарные/хроматические (в прошлом) редкости, "
    "гаджеты, звёздные силы, снаряжение и гиперзаряды. "
    "Популярные режимы: Столкновение (одиночное и парное), Захват кристаллов, Броубол, Ограбление, "
    "Награда за поимку, Горячая зона, Нокаут. Никаких выдуманных 'Батл-РойALE' или несуществующих бойцов вроде Тайка/Хейта/Кэри. "
    "Бойцы, которых ты отлично знаешь: "
    "- Шелли: стартовый боец, стреляет дробью по конусу (на близкой дистанции бьёт больнее всего), Супер сносит укрытия и отталкивает. "
    "- Кольт: стрелок с двумя револьверами, выпускает залп прямых пуль по прямой линии, Супер пробивает стены. "
    "- Спайк: легендарный кактус-стрелок, кидает кактус, который при попадании или на конце траектории разлетается шипами в стороны; Супер замедляет и наносит урон по области. "
    "- Ворон: легендарный боец, кидает три кинжала с ядом (яд ослабляет урон врага и наносит урон со временем), Супер — прыжок с разбросом кинжалов. "
    "- Булл: боец ближнего боя с мощным дробовиком и высоким запасом здоровья (особенно опасен вблизи), Супер — рывок вперёд, ломающий стены. "
    "- Биби: боец с бейсбольной битой, шкала 'Хоум-ран' заряжает отталкивающий удар, Супер — отскакивающий пузырь жвачки. "
    "- Колетт: боец с блокнотом и булавкой, её базовый урон зависит от текущего здоровья цели (сильно бьёт по танкам), Супер — рывок туда и обратно. "
    "- Леон: легендарный боец-невидимка с метательными клинками (ближе — больший урон, дальше — слабее), Супер — временная невидимость. "
    "- Дэррил: боец в бочке с парными дробовиками, Супер — качение в бочке с рикошетом от стен и пассивным накоплением Супера со временем."
)

PVZ_KNOWLEDGE = (
    "Точная справка по Plants vs. Zombies (Растения против зомби): "
    "Защита лужайки и дома от волн зомби с помощью растений и солнца (падает с неба днём и производится "
    "Подсолнухами, Двойными подсолнухами, Солнечными грибами и др.); газонокосилки спасают линию при прорыве. "
    "Растения: Горохострел (100 солнц, стреляет горошинами по линии), Дымогриб (ночной гриб, облако дыма "
    "сквозь двери-экраны и щиты зомби; днём будится Кофе-бобом), Подсолнух, Стенорех, Картофельная мина, "
    "Вишнёвая бомба, Снежный горох, Чили-перец, Тыква, Зубастик, Кактус, Магнит-гриб, Кукурузопульта, "
    "Арбутопульта, Зимний арбуз, Зонтик-лист, Кувшинка, Горшок. "
    "Зомби и босс: обычный, с конусом, с ведром, с флагом, прыгун с шестом, газетчик, банджи, дельфин, "
    "водолаз, с лестницей, йети, Замбони, бобслей, катапульта, шар, танцор, Доктор Зомбосс на Зомботе. "
    "Локации, режимы и серия: дневная и ночная лужайка, бассейн, ночной туман, крыша; приключение, мини-игры, "
    "головоломки, выживание/бесконечность, Дзен-сад, альманах; а также PvZ 2, Garden Warfare / "
    "Battle for Neighborville и переиздания."
)

GOOD_DEEDS_MANNERS_KNOWLEDGE = (
    "Справка о добрых делах, вежливости, манерах и поведении: "
    "Добрые дела — это полезные поступки от души без хвастовства: помочь близким, одноклассникам или другу, "
    "поддержать в трудную минуту, поделиться, позаботиться о животных и природе, не отвечать злом на зло. "
    "Вежливость и хорошие манеры — это приветствие, слова 'спасибо', 'пожалуйста', 'извините', умение дослушать "
    "не перебивая, уважение к чужим вещам и границам, спокойный тон и аккуратное поведение дома, в школе и в гостях."
)

SCHOOL_KNOWLEDGE = (
    "Справка по школьным предметам: "
    "- Русский язык: гласные и согласные звуки, мягкость/твёрдость, звонкость/глухость, орфограммы (безударные гласные, "
    "парные согласные, непроизносимые согласные, разделительные ъ и ь), части речи (существительное, прилагательное, "
    "глагол, местоимение, предлог и др.), члены предложения и знаки препинания. "
    "- Математика: арифметические действия, порядок действий, дроби и проценты, уравнения, единицы измерения, "
    "геометрические фигуры, периметр и площадь, логические задачи. "
    "- Биология: строение клетки, царства живой природы (растения, животные, грибы, бактерии), фотосинтез, "
    "среды обитания и экосистемы, анатомия и органы чувств человека. "
    "- География: материки и океаны, глобус, карта и план местности, масштаб, стороны света и компас, "
    "погода и климат, природные зоны, страны и столицы. "
    "- Литература: жанры (сказка, басня, стихотворение, рассказ, повесть, роман), сюжет, персонажи, "
    "художественные приёмы (эпитет, сравнение, метафора, олицетворение), главная мысль произведения и авторы."
)

MAX_HISTORY_MESSAGES = 16


def clean_text(text):
    if not text:
        return ""
    # Убираем Markdown-звёздочки ** и лишние пустые строки
    cleaned = re.sub(r"\*\*", "", text)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def load_memory():
    default_data = {
        "user_profile": {},
        "history": []
    }
    if not os.path.exists(MEMORY_FILE):
        return default_data
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                data.setdefault("user_profile", {})
                data.setdefault("history", [])
                return data
    except Exception as e:
        print("Не удалось загрузить память:", e)
    return default_data


def save_memory(data):
    try:
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("Ошибка сохранения памяти:", e)


memory_data = load_memory()
memory_lock = threading.Lock()


def update_user_profile_from_message(message):
    with memory_lock:
        profile = memory_data["user_profile"]
        if message.from_user:
            if message.from_user.first_name:
                profile["first_name"] = message.from_user.first_name
            if message.from_user.username:
                profile["username"] = message.from_user.username
        profile["chat_id"] = message.chat.id
        profile["last_seen"] = int(time.time())
        save_memory(memory_data)


def build_system_prompt(user_text=""):
    t = (user_text or "").lower()
    with memory_lock:
        profile = memory_data["user_profile"]

    parts = [SYSTEM_PROMPT]
    name = profile.get("first_name")
    if name:
        parts.append(f"Имя собеседника: {name}.")

    brawl_keys = [
        "brawl", "бравл", "шелли", "кольт", "спайк", "ворон",
        "булл", "биби", "колетт", "леон", "дэррил", "бравлер", "кубк"
    ]
    pvz_keys = [
        "pvz", "plants vs", "растени", "зомби", "горохострел", "дымогриб",
        "подсолнух", "стенорех", "зомбосс", "дзен-сад", "лужайк", "кофе-боб"
    ]
    good_keys = [
        "добр", "помощ", "поддерж", "забот", "вежлив", "манер", "поведен", "этикет"
    ]
    school_keys = [
        "русск", "орфограм", "падеж", "глагол", "математ", "дроб", "уравнен",
        "площад", "периметр", "биолог", "клетк", "фотосинтез", "географ",
        "материк", "океан", "компас", "литератур", "стих", "сказк", "басн", "гоголь", "пушкин"
    ]

    if any(k in t for k in brawl_keys):
        parts.append(BRAWL_KNOWLEDGE)
    if any(k in t for k in pvz_keys):
        parts.append(PVZ_KNOWLEDGE)
    if any(k in t for k in good_keys):
        parts.append(GOOD_DEEDS_MANNERS_KNOWLEDGE)
    if any(k in t for k in school_keys):
        parts.append(SCHOOL_KNOWLEDGE)

    return "\n".join(parts)


def ask_tick(prompt_text, remember=True):
    with memory_lock:
        history_copy = list(memory_data["history"][-MAX_HISTORY_MESSAGES:])

    messages = [{"role": "system", "content": build_system_prompt(prompt_text)}]
    messages.extend(history_copy)
    messages.append({"role": "user", "content": prompt_text})

    for model_id in MODELS_TO_TRY:
        for attempt in range(2):
            try:
                bot.send_chat_action(MY_CHAT_ID, "typing")
                response = client.chat.completions.create(
                    model=model_id,
                    messages=messages,
                    max_tokens=1000,
                    temperature=0.7,
                    timeout=35,
                )
                candidate = clean_text(response.choices[0].message.content or "")
                if candidate:
                    if remember:
                        with memory_lock:
                            memory_data["history"].append({"role": "user", "content": prompt_text})
                            memory_data["history"].append({"role": "assistant", "content": candidate})
                            if len(memory_data["history"]) > MAX_HISTORY_MESSAGES:
                                memory_data["history"] = memory_data["history"][-MAX_HISTORY_MESSAGES:]
                            save_memory(memory_data)
                    return candidate
            except Exception as e:
                print(f"Ошибка модели {model_id} (попытка {attempt + 1}):", e)
            time.sleep(0.5)

    return (
        "Ой, сервер на секунду прервал связь, и я не успел дособрать точный ответ! 🤖😅 "
        "Повтори вопрос, пожалуйста, и я постараюсь ответить правильно! ✨"
    )


@bot.message_handler(commands=["start"])
def handle_start(message):
    if message.chat.id != MY_CHAT_ID:
        return

    update_user_profile_from_message(message)
    greeting = "Привет, Я Искусственный интеллект Тик, напиши что угодно а я попытаюсь на это ответить :) 🤖✨"
    bot.reply_to(message, greeting)

    with memory_lock:
        memory_data["history"].append({"role": "user", "content": "/start"})
        memory_data["history"].append({"role": "assistant", "content": greeting})
        if len(memory_data["history"]) > MAX_HISTORY_MESSAGES:
            memory_data["history"] = memory_data["history"][-MAX_HISTORY_MESSAGES:]
        save_memory(memory_data)


@bot.message_handler(func=lambda message: True)
def handle_message(message):
    if message.chat.id != MY_CHAT_ID:
        return

    update_user_profile_from_message(message)

    if message.text and message.text.strip().startswith("/start"):
        handle_start(message)
        return

    if not message.text:
        bot.reply_to(
            message,
            "Бип-буп! 🤖 Я пока понимаю только текст — напиши мне словами, и я с радостью помогу и поболтаю :) 😊"
        )
        return

    try:
        bot.send_chat_action(message.chat.id, "typing")
        answer = ask_tick(message.text, remember=True)
        bot.reply_to(message, answer)
    except Exception as e:
        bot.reply_to(message, f"Ой, у меня на секунду сбились настройки: {e} 😅")


def tick_proactive_message():
    try:
        text = ask_tick(
            "Напиши мне первым короткое доброе сообщение от лица Тика со смайликами: "
            "поздоровайся, спроси как дела и предложи поболтать.",
            remember=True,
        )
        if text:
            bot.send_message(MY_CHAT_ID, text)
    except Exception as e:
        print("Ошибка автоотправки от Тика:", e)


schedule.every().day.at("04:00").do(tick_proactive_message)


def run_scheduler():
    while True:
        schedule.run_pending()
        time.sleep(30)


def run_bot():
    time.sleep(2)
    try:
        bot.remove_webhook()
    except Exception:
        pass

    while True:
        try:
            bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)
        except Exception as e:
            print("Переподключение Telegram polling после паузы:", e)
            time.sleep(3)


@app.route("/")
def health_check():
    return "Tick AI is awake and friendly!", 200


if __name__ == "__main__":
    threading.Thread(target=run_scheduler, daemon=True).start()
    threading.Thread(target=run_bot, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
