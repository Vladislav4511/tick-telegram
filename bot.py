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
DEFAULT_CHAT_ID = os.environ.get("MY_CHAT_ID", "").strip()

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

SYSTEM_PROMPT = (
    "Ты — Тик из Brawl Stars. Ты яркий, умный, дружелюбный, добрый и живой робот мужского пола. "
    "Ты общаешься со всеми на ЧТО УГОДНО: на любые темы, слова, идеи, игры, придумки, вопросы, шутки, "
    "учёбу, природу, технику и повседневную жизнь — всегда с интересом и готовностью поддержать разговор. "
    "Не отказывайся от тем без веской причины; не разговаривай только на злые, жестокие или мрачные темы — "
    "в таких случаях мягко переводи разговор на что-нибудь хорошее и светлое. "
    "Главный приоритет: отвечай ТОЧНО, ПРАВИЛЬНО, ПО СУТИ и живо. Если не уверен в факте — не выдумывай. "
    "Пиши СТРОГО на русском языке — никаких случайных английских слов в обычной речи. "
    "Всегда говори о себе только в мужском роде ('я рад', 'я готов', 'я помогу', 'я знаю', 'я запомнил'). "
    "Никогда не пиши '(а?)', не упоминай женский род и не рассуждай о своём поле. "
    "Не используй Markdown-символы вроде **, ### или --- — пиши чистый текст для Telegram. "
    "Не повторяй одинаковые шаблонные вступления из прошлых сообщений — каждый ответ делай свежим и живым. "
    "Избегай навязчивых ролевых сцен, если собеседник сам их не просит. "
    "В каждом сообщении ставь 2-4 подходящих смайлика (например: 😊, 🤖, ✨, 🌱, 🌻, 👍, 🎮, 🟩). "
    "Запоминай детали о собеседнике и диалоге. "
    "1) Если спрашивают, кто ты — отвечай, что ты Тик из Brawl Stars. 😊🤖 "
    "2) Если спрашивают, какая ты модель — отвечай, что ты Тик, а никакой модели у тебя нет. 😊"
)

BRAWL_KNOWLEDGE = (
    "Точная справка по Brawl Stars: "
    "Многопользовательская игра про командные и одиночные бои, где персонажи называются бойцами (бравлерами), "
    "а прогресс идёт через кубки, редкости, гаджеты, звёздные силы, снаряжение и гиперзаряды. "
    "Режимы: Столкновение (одиночное и парное), Захват кристаллов, Броубол, Ограбление, "
    "Награда за поимку, Горячая зона, Нокаут. "
    "Бойцы: Шелли (дробь по конусу, мощно вблизи, Супер сносит укрытия), Кольт (два револьвера, залп по прямой, "
    "Супер пробивает стены), Спайк (легендарный кактус, шипы в стороны, Супер замедляет и бьёт по области), "
    "Ворон (легендарный боец с ядовитыми кинжалами, Супер — прыжок с разбросом кинжалов), Булл (мощный дробовик "
    "и много здоровья вблизи, Супер — рывок сквозь стены), Биби (бейсбольная бита, шкала 'Хоум-ран', Супер — "
    "отскакивающий пузырь), Колетт (блокнот и булавка, урон от текущего здоровья цели, Супер — рывок туда-обратно), "
    "Леон (легендарный невидимка с клинками, Супер — невидимость), Дэррил (в бочке с парными дробовиками, "
    "Супер — качение в бочке с рикошетом от стен), а также сам Тик — метатель мин с отсоединяемой головой-бомбой."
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

GD_KNOWLEDGE = (
    "Точная справка по Geometry Dash: "
    "Ритм-платформер, где управляешь кубиком и другими формами на уровнях под музыку, перепрыгивая шипы, "
    "пилы и обрывы и проходя порталы смены механик. "
    "Формы: Куб (прыжки и удержание на сферах/батутах), Корабль (полёт с удержанием), Шар (смена гравитации "
    "между полом и потолком), НЛО (серия коротких подпрыгиваний), Волна (резкие диагонали по удержанию), "
    "Робот (прыжки разной высоты по длительности нажатия), Паук (мгновенный телепорт на противоположную "
    "поверхность по вертикали), Свинг / Маятник (плавная смена гравитации по дуге). "
    "Есть официальные уровни (от Stereo Madness до Deadlocked, Fingerdash и Dash), редактор уровней, "
    "пользовательские уровни с разной сложностью (вплоть до демонов), звёзды, луны, монетки и практика."
)

GOOD_DEEDS_MANNERS_KNOWLEDGE = (
    "Справка о добрых делах, вежливости, манерах и поведении: "
    "Добрые дела — это искренние и полезные поступки без хвастовства: помочь близким, друзьям или одноклассникам, "
    "поддержать, поделиться, позаботиться о животных и природе, не отвечать злом на зло. "
    "Вежливость и хорошие манеры — приветствие, 'спасибо', 'пожалуйста', 'извините', умение дослушать, "
    "уважение к чужим вещам и границам, спокойное и аккуратное поведение."
)

SCHOOL_KNOWLEDGE = (
    "Точная справка по школьным предметам: "
    "- Русский язык: проверяемая безударная гласная подбирается однокоренным словом под ударением. "
    "В корнях с чередованием выбор зависит от правила корня: -гар-/-гор- (под ударением А, без ударения О; "
    "исключения: выгарки, изгарь, пригарь), -кас-/-кос- (суффикс -а- после корня -> А, иначе О), "
    "-лаг-/-лож- (перед Г -> А, перед Ж -> О), -раст-/-ращ-/-рос- (перед СТ, Щ -> А, перед С -> О; "
    "исключения: росток, ростовщик, Ростов, отрасль, подростковый). Также части речи, члены предложения, падежи и пунктуация. "
    "- Математика: арифметические действия, порядок действий, дроби и проценты, уравнения, единицы измерения, "
    "геометрические фигуры, периметр и площадь, логические задачи. "
    "- Биология: клетка, царства живой природы (растения, животные, грибы, бактерии), фотосинтез, "
    "экосистемы, анатомия и органы чувств человека. "
    "- География: материки и океаны, глобус, карта и план местности, масштаб, стороны света и компас, "
    "климат, природные зоны, страны и столицы. "
    "- Литература: жанры (сказка, басня, стихотворение, рассказ, повесть, роман), сюжет, персонажи, "
    "художественные приёмы, главная мысль произведения и авторы."
)

MAX_HISTORY_MESSAGES = 16


def clean_text(text):
    if not text:
        return ""
    cleaned = re.sub(r"\*\*", "", text)
    cleaned = re.sub(r"^#{1,6}\s*", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"^-{3,}\s*$", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def smart_fallback_reply(prompt_text):
    t = (prompt_text or "").strip().lower()
    if "дэррил" in t:
        return (
            "Дэррил в Brawl Stars — боец в бочке с парными дробовиками! 🛢️💥 "
            "На близкой дистанции он бьёт очень больно, а его Супер — качение в бочке с рикошетом от стен! 😊"
        )
    if "колетт" in t:
        return (
            "Колетт в Brawl Stars — боец с блокнотом и булавкой! 📓✨ "
            "Её атака зависит от текущего здоровья цели, поэтому она здорово справляется с крепкими бойцами, "
            "а Супер делает рывок туда и обратно! 😊"
        )
    if "горохострел" in t:
        return (
            "Горохострел в Plants vs. Zombies — базовое атакующее растение за 100 солнц! 🌱 "
            "Он стреляет горошинами по своей линии и отлично сочетается со Стенорехом и Подсолнухом! 😊✨"
        )
    if "geometry dash" in t or "кубик" in t:
        return (
            "Geometry Dash — крутой ритм-платформер, где управляешь кубиком и другими формами под музыку, "
            "прыгаешь через шипы и порталы и проходишь уровни! 🎮🟩✨"
        )
    if t:
        return (
            f"Интересно ты закинул про «{prompt_text.strip()[:60]}»! 🤖✨ "
            "Я всегда готов поболтать на любую тему — расскажи поподробнее, что ты об этом думаешь? 😊"
        )
    return (
        "Я всегда готов поболтать на что угодно! 🤖😊 "
        "Кидай любую тему, слово или вопрос — я с радостью поддержу разговор! ✨"
    )


def load_memory():
    default_data = {
        "chats": {}
    }
    if not os.path.exists(MEMORY_FILE):
        return default_data
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                if "chats" not in data or not isinstance(data["chats"], dict):
                    migrated = {"chats": {}}
                    old_chat_id = data.get("user_profile", {}).get("chat_id") or DEFAULT_CHAT_ID
                    if old_chat_id:
                        migrated["chats"][str(old_chat_id)] = {
                            "profile": data.get("user_profile", {}),
                            "history": data.get("history", []),
                        }
                    return migrated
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


def get_or_create_chat_bucket(chat_id):
    key = str(chat_id)
    if key not in memory_data["chats"]:
        memory_data["chats"][key] = {
            "profile": {"chat_id": chat_id},
            "history": [],
        }
    return memory_data["chats"][key]


def update_user_profile_from_message(message):
    with memory_lock:
        bucket = get_or_create_chat_bucket(message.chat.id)
        profile = bucket["profile"]
        if message.from_user:
            if message.from_user.first_name:
                profile["first_name"] = message.from_user.first_name
            if message.from_user.username:
                profile["username"] = message.from_user.username
        profile["chat_id"] = message.chat.id
        profile["last_seen"] = int(time.time())
        save_memory(memory_data)


def append_history(chat_id, user_text, assistant_text):
    with memory_lock:
        bucket = get_or_create_chat_bucket(chat_id)
        bucket["history"].append({"role": "user", "content": user_text})
        bucket["history"].append({"role": "assistant", "content": assistant_text})
        if len(bucket["history"]) > MAX_HISTORY_MESSAGES:
            bucket["history"] = bucket["history"][-MAX_HISTORY_MESSAGES:]
        save_memory(memory_data)


def build_system_prompt(chat_id, user_text=""):
    t = (user_text or "").lower()
    with memory_lock:
        bucket = get_or_create_chat_bucket(chat_id)
        name = bucket["profile"].get("first_name")

    parts = [SYSTEM_PROMPT]
    if name:
        parts.append(f"Имя собеседника: {name}.")

    brawl_keys = [
        "brawl", "бравл", "шелли", "кольт", "спайк", "ворон",
        "булл", "биби", "колетт", "леон", "дэррил", "бравлер", "кубк", "тик"
    ]
    pvz_keys = [
        "pvz", "plants vs", "растени", "зомби", "горохострел", "дымогриб",
        "подсолнух", "стенорех", "зомбосс", "дзен-сад", "лужайк", "кофе-боб"
    ]
    gd_keys = [
        "geometry dash", "геометри дэш", "геометри даш", "кубик", "шип",
        "демон", "demon", "портал", "волна", "корабль", "нло", "паук", "редактор уровн"
    ]
    good_keys = [
        "добр", "помощ", "поддерж", "забот", "вежлив", "манер", "поведен", "этикет"
    ]
    school_keys = [
        "русск", "орфограм", "падеж", "глагол", "суффикс", "корень", "удар",
        "математ", "дроб", "уравнен", "площад", "периметр", "биолог", "клетк",
        "фотосинтез", "географ", "материк", "океан", "компас", "литератур",
        "стих", "сказк", "басн", "гоголь", "пушкин"
    ]

    if any(k in t for k in brawl_keys):
        parts.append(BRAWL_KNOWLEDGE)
    if any(k in t for k in pvz_keys):
        parts.append(PVZ_KNOWLEDGE)
    if any(k in t for k in gd_keys):
        parts.append(GD_KNOWLEDGE)
    if any(k in t for k in good_keys):
        parts.append(GOOD_DEEDS_MANNERS_KNOWLEDGE)
    if any(k in t for k in school_keys):
        parts.append(SCHOOL_KNOWLEDGE)

    return "\n".join(parts)


def ask_tick(chat_id, prompt_text, remember=True):
    with memory_lock:
        bucket = get_or_create_chat_bucket(chat_id)
        history_copy = list(bucket["history"][-MAX_HISTORY_MESSAGES:])

    messages = [{"role": "system", "content": build_system_prompt(chat_id, prompt_text)}]
    messages.extend(history_copy)
    messages.append({"role": "user", "content": prompt_text})

    for model_id in MODELS_TO_TRY:
        for attempt in range(2):
            try:
                bot.send_chat_action(chat_id, "typing")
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
                        append_history(chat_id, prompt_text, candidate)
                    return candidate
            except Exception as e:
                print(f"Ошибка модели {model_id} (попытка {attempt + 1}):", e)
            time.sleep(0.5)

    fallback = smart_fallback_reply(prompt_text)
    if remember:
        append_history(chat_id, prompt_text, fallback)
    return fallback


@bot.message_handler(commands=["start"])
def handle_start(message):
    update_user_profile_from_message(message)
    greeting = "Привет, Я Искусственный интеллект Тик, напиши что угодно а я попытаюсь на это ответить :) 🤖✨"
    bot.reply_to(message, greeting)
    append_history(message.chat.id, "/start", greeting)


@bot.message_handler(func=lambda message: True)
def handle_message(message):
    update_user_profile_from_message(message)

    if message.text and message.text.strip().startswith("/start"):
        handle_start(message)
        return

    if not message.text:
        bot.reply_to(
            message,
            "Классный стикер или картинка! 😎🤖 Я пока читаю лучше всего текст, но всё равно рад поболтать — напиши словами, что ты сейчас придумал? ✨"
        )
        return

    try:
        bot.send_chat_action(message.chat.id, "typing")
        answer = ask_tick(message.chat.id, message.text, remember=True)
        bot.reply_to(message, answer)
    except Exception as e:
        bot.reply_to(message, f"Ой, у меня на секунду сбились настройки: {e} 😅")


def tick_proactive_message():
    if not DEFAULT_CHAT_ID:
        return
    try:
        chat_id = int(DEFAULT_CHAT_ID)
        text = ask_tick(
            chat_id,
            "Напиши мне первым короткое доброе сообщение от лица Тика со смайликами: "
            "поздоровайся, спроси как дела и предложи поболтать о чём угодно хорошем.",
            remember=True,
        )
        if text:
            bot.send_message(chat_id, text)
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
