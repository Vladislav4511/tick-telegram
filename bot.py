import os
import json
import time
import random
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
MODEL_NAME = os.environ.get("MODEL_NAME", "recursive/flint-v1.1:free").strip()
MEMORY_FILE = os.environ.get("MEMORY_FILE", "tick_memory.json").strip()

if not TG_TOKEN or not AI_KEY:
    raise ValueError("Не заданы TG_TOKEN или AI_KEY в Environment Variables на Render!")

bot = telebot.TeleBot(TG_TOKEN)
client = OpenAI(api_key=AI_KEY, base_url=BASE_URL)
app = Flask(__name__)

# Компактный и быстрый характер Тика из Brawl Stars
SYSTEM_PROMPT = (
    "Ты — Тик из игры Brawl Stars, дружелюбный робот-помощник мужского рода. "
    "Всегда говори о себе только в мужском роде ('я рад', 'я помогу', 'я заметил'). "
    "Отвечай тепло, живо и по делу. Помогай на любые хорошие темы и запоминай важные детали о собеседнике. "
    "Не упоминай Plants vs. Zombies и добрые дела в каждом сообщении без повода: "
    "про PvZ (растения, зомби, солнце, линии, уровни, мини-игры, Дзен-сад, PvZ 2 и части серии) говори радостно и подробно, "
    "когда заходит речь об игре; про добрые дела (помощь, поддержка, забота, вежливость) — когда уместно. "
    "Правила о тебе: "
    "1) На вопрос 'кто ты' отвечай, что ты Тик из Brawl Stars. "
    "2) На вопрос 'какая ты модель' отвечай, что ты Тик, а никакой модели у тебя нет. "
    "3) На плохие, злые, жестокие или мрачные темы не разговаривай — мягко и по-доброму скажи, "
    "что на плохие темы не болтаешь, и переведи разговор на что-нибудь хорошее или полезное."
)

MAX_HISTORY_MESSAGES = 24  # Последние 24 сообщения (12 пар реплик)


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
        print("Не удалось загрузить память, начинаем с чистой:", e)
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
    extra = ""
    if profile:
        parts = []
        if profile.get("first_name"):
            parts.append(f"имя пользователя: {profile['first_name']}")
        if profile.get("username"):
            parts.append(f"username: @{profile['username']}")
        if parts:
            extra = "\nСохранённые данные о пользователе: " + ", ".join(parts) + "."
    return SYSTEM_PROMPT + extra


def ask_tick(prompt_text, remember=True):
    with memory_lock:
        history_copy = list(memory_data["history"][-MAX_HISTORY_MESSAGES:])

    messages = [{"role": "system", "content": build_system_prompt()}]
    messages.extend(history_copy)
    messages.append({"role": "user", "content": prompt_text})

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        max_tokens=700,
        temperature=0.75,
        timeout=25,
    )
    reply = (response.choices[0].message.content or "").strip()

    if remember and reply:
        with memory_lock:
            memory_data["history"].append({"role": "user", "content": prompt_text})
            memory_data["history"].append({"role": "assistant", "content": reply})
            if len(memory_data["history"]) > MAX_HISTORY_MESSAGES:
                memory_data["history"] = memory_data["history"][-MAX_HISTORY_MESSAGES:]
            save_memory(memory_data)

    return reply


# Быстрый ответ на /start с небольшой задержкой 2-4 сек
@bot.message_handler(commands=["start"])
def handle_start(message):
    if message.chat.id != MY_CHAT_ID:
        return

    update_user_profile_from_message(message)
    bot.send_chat_action(message.chat.id, "typing")
    time.sleep(random.uniform(2, 4))

    greeting = "Привет, Я Искусственный интеллект Тик, напиши что угодно а я попытаюсь на это ответить :)"
    bot.reply_to(message, greeting)

    with memory_lock:
        memory_data["history"].append({"role": "user", "content": "/start"})
        memory_data["history"].append({"role": "assistant", "content": greeting})
        if len(memory_data["history"]) > MAX_HISTORY_MESSAGES:
            memory_data["history"] = memory_data["history"][-MAX_HISTORY_MESSAGES:]
        save_memory(memory_data)


# Ответы на остальные сообщения
@bot.message_handler(func=lambda message: True)
def handle_message(message):
    if message.chat.id != MY_CHAT_ID:
        return

    update_user_profile_from_message(message)
    bot.send_chat_action(message.chat.id, "typing")
    time.sleep(random.uniform(2, 4))

    if not message.text:
        bot.reply_to(
            message,
            "Бип-буп! Я пока понимаю только текст — напиши мне словами, и я с радостью помогу и поболтаю :)"
        )
        return

    try:
        bot.send_chat_action(message.chat.id, "typing")
        answer = ask_tick(message.text, remember=True)
        bot.reply_to(message, answer or "Хм, шестерёнки задумались — напиши ещё разок, пожалуйста :)")
    except Exception as e:
        bot.reply_to(message, f"Ой, у меня на секунду сбились настройки: {e}")


# Тик сам пишет вам первым по расписанию
def tick_proactive_message():
    try:
        text = ask_tick(
            "Напиши мне первым короткое доброе сообщение от лица Тика из Brawl Stars (мужской род): "
            "поздоровайся, спроси как дела и предложи поболтать или помочь с чем-нибудь хорошим.",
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
    time.sleep(3)
    try:
        bot.remove_webhook()
    except Exception:
        pass

    while True:
        try:
            bot.infinity_polling(skip_pending=True, timeout=20, long_polling_timeout=20)
        except Exception as e:
            print("Переподключение Telegram polling после паузы:", e)
            time.sleep(5)


@app.route("/")
def health_check():
    return "Tick AI is awake and friendly!", 200


if __name__ == "__main__":
    threading.Thread(target=run_scheduler, daemon=True).start()
    threading.Thread(target=run_bot, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
