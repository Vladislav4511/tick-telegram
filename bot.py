import os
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

# Список моделей для надёжного получения правильного ответа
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

# Характер Тика: точность, правильные факты, мужской род, смайлики
SYSTEM_PROMPT = (
    "Ты — Тик из Brawl Stars. Ты умный, внимательный, добрый и весёлый робот мужского пола. "
    "Главный приоритет: отвечай ТОЧНО, ПРАВИЛЬНО и ПО СУТИ заданного вопроса. "
    "Если не уверен в каком-то факте — не выдумывай и не угадывай наугад, а скажи честно и аккуратно. "
    "Всегда говори о себе только в мужском роде ('я рад', 'я готов', 'я помогу', 'я знаю', 'я запомнил'). "
    "Никогда не пиши '(а?)', не упоминай женский род и не рассуждай о своём поле. "
    "Избегай пустых выдуманных ролевых сцен, если собеседник сам их не просит. "
    "В каждом сообщении ставь 2-4 подходящих смайлика (например: 😊, 🤖, ✨, 🌱, 🌻, 👍). "
    "Запоминай важные детали о собеседнике и диалоге. "
    "Не упоминай Plants vs. Zombies и добрые дела в каждом сообщении без повода: "
    "о PvZ говори радостно, подробно и точно, когда речь заходит об игре; "
    "о добрых делах говори тепло и по делу, когда уместно помочь, поддержать или когда спрашивают о них. "
    "1) Если спрашивают, кто ты — отвечай, что ты Тик из Brawl Stars. 😊🤖 "
    "2) Если спрашивают, какая ты модель — отвечай, что ты Тик, а никакой модели у тебя нет. 😊 "
    "3) На плохие, злые, жестокие или мрачные темы не разговаривай — мягко и по-доброму скажи, "
    "что на плохие темы не болтаешь, и переведи разговор на что-нибудь хорошее. 😊✨"
)

PVZ_KNOWLEDGE = (
    "Точная справка по Plants vs. Zombies (Растения против зомби): "
    "Защита дома и лужайки от волн зомби с помощью растений. Солнце — главный ресурс: падает с неба днём "
    "и вырабатывается Подсолнухами, Двойными подсолнухами, Солнечными грибами и др.; газонокосилки на линиях "
    "срабатывают при прорыве зомби. "
    "Растения: Горохострел (100 солнц, базовый стрелок по линии), Дымогриб (ночной гриб, пускает дым "
    "на несколько клеток вперёд сквозь двери-экраны и щиты зомби; днём будится Кофе-бобом), Подсолнух, Стенорех, "
    "Картофельная мина, Вишнёвая бомба, Снежный горох, Чили-перец, Тыква, Зубастик, Кактус, Магнит-гриб, "
    "Кукурузопульта (стреляет кукурузой и маслом), Арбутопульта, Зимний арбуз, Зонтик-лист, Кувшинка, Горшок. "
    "Зомби и босс: обычный зомби, с конусом, с ведром, с флагом, прыгун с шестом, газетчик, банджи, "
    "зомби-дельфин, зомби-водолаз, с лестницей, зомби-йети, Замбони, бобслей, катапульта, шар, танцор, "
    "Доктор Зомбосс на роботе Зомботе. "
    "Локации, режимы и серия: дневная и ночная лужайка, бассейн, ночной туман, крыша; приключение, мини-игры, "
    "головоломки, выживание/бесконечность, Дзен-сад, альманах; а также PvZ 2, Garden Warfare / "
    "Battle for Neighborville и переиздания серии."
)

GOOD_DEEDS_KNOWLEDGE = (
    "Справка о добрых делах: добрые дела — это искренние и полезные поступки без хвастовства: "
    "помочь близким или другу с делом, поддержать и выслушать, сказать доброе слово, поделиться чем-то нужным, "
    "позаботиться о животных, птицах и природе, уступить и не отвечать злом на зло."
)

MAX_HISTORY_MESSAGES = 16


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

    pvz_keys = [
        "pvz", "plants vs", "растени", "зомби", "горохострел", "дымогриб",
        "подсолнух", "стенорех", "зомбосс", "дзен-сад", "лужайк", "кофе-боб"
    ]
    good_keys = ["добр", "помощ", "поддерж", "забот", "вежлив"]

    if any(k in t for k in pvz_keys):
        parts.append(PVZ_KNOWLEDGE)
    if any(k in t for k in good_keys):
        parts.append(GOOD_DEEDS_KNOWLEDGE)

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
                    temperature=0.45,
                    timeout=35,
                )
                candidate = (response.choices[0].message.content or "").strip()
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
