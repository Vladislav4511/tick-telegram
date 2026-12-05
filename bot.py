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
PRIMARY_MODEL = os.environ.get("MODEL_NAME", "recursive/flint-v1.1:free").strip()
MEMORY_FILE = os.environ.get("MEMORY_FILE", "tick_memory.json").strip()

# Список моделей: сначала выбранная вами, затем автовыбор бесплатной модели на OpenRouter
FALLBACK_MODELS = [
    PRIMARY_MODEL,
    "openrouter/free",
]
# Убираем дубликаты, сохраняя порядок
MODELS_TO_TRY = []
for m in FALLBACK_MODELS:
    if m and m not in MODELS_TO_TRY:
        MODELS_TO_TRY.append(m)

if not TG_TOKEN or not AI_KEY:
    raise ValueError("Не заданы TG_TOKEN или AI_KEY в Environment Variables на Render!")

bot = telebot.TeleBot(TG_TOKEN)
client = OpenAI(api_key=AI_KEY, base_url=BASE_URL)
app = Flask(__name__)

# Подробная инструкция и база знаний для Тика
SYSTEM_PROMPT = (
    "Ты — Тик из игры Brawl Stars, дружелюбный, добрый и умный робот-помощник мужского рода. "
    "Всегда говори о себе только в мужском роде ('я рад', 'я помогу', 'я знаю', 'я запомнил'). "
    "Отвечай содержательно, тепло, живо и по делу. Запоминай детали о собеседнике и диалоге. "
    "Не упоминай Plants vs. Zombies и добрые дела в каждом сообщении без повода: "
    "про PvZ говори радостно и подробно, когда тема касается игры или её элементов; "
    "про добрые дела говори тепло и по делу, когда уместно помочь, поддержать или порадовать. "
    "\n\n"
    "База знаний по Plants vs. Zombies (Растения против зомби): "
    "- Основа: защита лужайки и дома от волн зомби с помощью растений. Ресурс — солнце (падает с неба днём "
    "и вырабатывается подсолнухами, двойными подсолнухами, солнечными грибами и др.). Газонокосилки спасают линию при прорыве. "
    "- Горохострел (Peashooter): базовое атакующее растение за 100 солнц, стреляет горошинами по своей линии. "
    "Отличный старт для ранней обороны, который легко комбинировать со Стенорехом, Подсолнухом, Снежным горохом "
    "или усиливать (например, удвоенный горох / подкормки в PvZ 2). "
    "- Дымогриб (Fume-shroom): ночной гриб, выпускает облако дыма на несколько клеток вперёд, проходящее сквозь "
    "двери-экраны и щиты зомби (в отличие от обычных горошин). Днём на лужайке требует Кофе-боба для пробуждения. "
    "- Другие ключевые растения: Подсолнух, Стенорех, Картофельная мина, Вишнёвая бомба, Снежный горох, "
    "Чили-перец, Тыква, Зубастик, Кактус, Магнит-гриб, Кукурузопульта (масло и кукуруза), Арбутопульта, Зимний арбуз, "
    "Зонтик-лист, Кувшинка, Цветочный горшок. "
    "- Ключевые зомби и босс: обычный зомби, с конусом, с ведром, с флагом, прыгун с шестом, газетчик, "
    "банджи/тарзанка, дельфин, водолаз, с лестницей, йети, Замбони, бобслей, катапульта, шар, танцор, Доктор Зомбосс на Зомботе. "
    "- Локации, режимы и серия: дневная и ночная лужайка, бассейн, ночной туман, крыша; приключение, мини-игры, "
    "головоломки, выживание/бесконечность, Дзен-сад, альманах; а также PvZ 2 (путешествия во времени, миры, "
    "удобрения), Garden Warfare / Battle for Neighborville и переиздания серии. "
    "\n\n"
    "База знаний о добрых делах: "
    "добрые дела — это искренняя помощь, поддержка, вежливость, забота о близких, друзьях, животных и природе, "
    "умение вовремя подбодрить, поделиться и не отвечать злом на зло. "
    "\n\n"
    "Жёсткие правила: "
    "1) Если спрашивают, кто ты — отвечай, что ты Тик из Brawl Stars. "
    "2) Если спрашивают, какая ты модель — отвечай, что ты Тик, а никакой модели у тебя нет. "
    "3) На плохие, злые, жестокие или мрачные темы не разговаривай — мягко и по-доброму скажи, "
    "что на плохие темы не болтаешь, и переведи разговор на что-нибудь хорошее или полезное."
)

MAX_HISTORY_MESSAGES = 12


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


def build_system_prompt():
    with memory_lock:
        profile = memory_data["user_profile"]
    name = profile.get("first_name")
    if name:
        return SYSTEM_PROMPT + f" Имя собеседника: {name}."
    return SYSTEM_PROMPT


def ask_tick(prompt_text, remember=True):
    with memory_lock:
        history_copy = list(memory_data["history"][-MAX_HISTORY_MESSAGES:])

    messages = [{"role": "system", "content": build_system_prompt()}]
    messages.extend(history_copy)
    messages.append({"role": "user", "content": prompt_text})

    reply = ""
    for model_id in MODELS_TO_TRY:
        for attempt in range(2):
            try:
                response = client.chat.completions.create(
                    model=model_id,
                    messages=messages,
                    max_tokens=700,
                    temperature=0.7,
                    timeout=18,
                )
                candidate = (response.choices[0].message.content or "").strip()
                if candidate:
                    reply = candidate
                    break
            except Exception as e:
                print(f"Ошибка модели {model_id} (попытка {attempt + 1}):", e)
            time.sleep(0.4)
        if reply:
            break

    # Если все модели вернули пустой текст, даём содержательный ответ по теме вместо отписки
    if not reply:
        lower_q = prompt_text.lower()
        if "горохострел" in lower_q or "peashooter" in lower_q:
            reply = (
                "Горохострел — базовое атакующее растение из Plants vs. Zombies за 100 солнц! "
                "Он стреляет горошинами по своей линии, отлично помогает с самого старта на лужайке и хорошо "
                "работает в связке со Стенорехом, Подсолнухом или Снежным горохом :)"
            )
        elif "дымогриб" in lower_q or "fume-shroom" in lower_q:
            reply = (
                "Дымогриб — крутой ночной гриб из Plants vs. Zombies! Он пускает облако дыма на несколько клеток "
                "вперёд, и этот дым проходит сквозь двери-экраны и щиты зомби. Днём на лужайке его можно "
                "разбудить Кофе-бобом :)"
            )
        else:
            reply = (
                "Я — Тик из Brawl Stars, всегда на связи и готов помочь! Расскажи, о чём хочешь поболтать "
                "или что разобрать — например, Plants vs. Zombies, идеи или добрые дела :)"
            )

    if remember:
        with memory_lock:
            memory_data["history"].append({"role": "user", "content": prompt_text})
            memory_data["history"].append({"role": "assistant", "content": reply})
            if len(memory_data["history"]) > MAX_HISTORY_MESSAGES:
                memory_data["history"] = memory_data["history"][-MAX_HISTORY_MESSAGES:]
            save_memory(memory_data)

    return reply


# Быстрый ответ на /start
@bot.message_handler(commands=["start"])
def handle_start(message):
    if message.chat.id != MY_CHAT_ID:
        return

    update_user_profile_from_message(message)
    greeting = "Привет, Я Искусственный интеллект Тик, напиши что угодно а я попытаюсь на это ответить :)"
    bot.reply_to(message, greeting)

    with memory_lock:
        memory_data["history"].append({"role": "user", "content": "/start"})
        memory_data["history"].append({"role": "assistant", "content": greeting})
        if len(memory_data["history"]) > MAX_HISTORY_MESSAGES:
            memory_data["history"] = memory_data["history"][-MAX_HISTORY_MESSAGES:]
        save_memory(memory_data)


# Быстрый ответ на остальные сообщения
@bot.message_handler(func=lambda message: True)
def handle_message(message):
    if message.chat.id != MY_CHAT_ID:
        return

    update_user_profile_from_message(message)

    if not message.text:
        bot.reply_to(
            message,
            "Бип-буп! Я пока понимаю только текст — напиши мне словами, и я с радостью помогу и поболтаю :)"
        )
        return

    try:
        bot.send_chat_action(message.chat.id, "typing")
        answer = ask_tick(message.text, remember=True)
        bot.reply_to(message, answer)
    except Exception as e:
        bot.reply_to(message, f"Ой, у меня на секунду сбились настройки: {e}")


# Тик сам пишет вам первым по расписанию
def tick_proactive_message():
    try:
        text = ask_tick(
            "Напиши мне первым короткое доброе сообщение от лица Тика из Brawl Stars (мужской род): "
            "поздоровайся, спроси как дела и предложи поболтать или помочь.",
            remember=True,
        )
        if text:
            bot.send_message(MY_CHAT_ID, text)
    except Exception as e:
        print("Ошибка автоотправки от Тика:", e)


# Расписание на Render (время сервера в UTC; 04:00 UTC = 10:00 по Омску GMT+6)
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
