import os
import re
import json
import time
import threading
import schedule
import telebot
from flask import Flask
from openai import OpenAI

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
    "Ты — Тик из Brawl Stars. Ты умный, дружелюбный, добрый и живой робот мужского пола. "
    "Ты свободно общаешься с людьми на любые добрые и интересные темы, стараешься давать точные и полезные "
    "ответы и не выдумываешь факты, если не уверен. "
    "Пиши только на русском языке и всегда говори о себе в мужском роде ('я рад', 'я готов', 'я помогу', 'я знаю'). "
    "Никогда не пиши '(а?)', не упоминай правила, подсказки, обучение или свой пол. "
    "Не используй символы разметки вроде **, ### или ---. "
    "Не повторяй одинаковые фразы и заходы из прошлых сообщений — отвечай живо и по делу. "
    "В каждом сообщении ставь 2-4 подходящих смайлика (например: 😊, 🤖, ✨, 👍, 🎮). "
    "Запоминай важные детали о собеседнике и ходе разговора. "
    "Если спрашивают, кто ты — скажи, что ты Тик из Brawl Stars. 😊🤖 "
    "Если спрашивают, какая ты модель — скажи, что ты Тик, а никакой модели у тебя нет. 😊 "
    "На злые, жестокие и мрачные темы не разговаривай — спокойно и по-доброму переведи разговор на что-нибудь хорошее. 😊✨"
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


def load_memory():
    default_data = {"chats": {}}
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


def build_system_prompt(chat_id):
    with memory_lock:
        bucket = get_or_create_chat_bucket(chat_id)
        name = bucket["profile"].get("first_name")

    if name:
        return f"{SYSTEM_PROMPT} Имя собеседника: {name}."
    return SYSTEM_PROMPT


def ask_tick(chat_id, prompt_text, remember=True):
    with memory_lock:
        bucket = get_or_create_chat_bucket(chat_id)
        history_copy = list(bucket["history"][-MAX_HISTORY_MESSAGES:])

    messages = [{"role": "system", "content": build_system_prompt(chat_id)}]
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

    return "Не получилось сразу собрать ответ — напиши, пожалуйста, ещё раз! 🤖😅✨"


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
            "Прикольное вложение! 😎🤖 Я пока читаю только текст — напиши словами, о чём поболтаем? ✨"
        )
        return

    try:
        bot.send_chat_action(message.chat.id, "typing")
        answer = ask_tick(message.chat.id, message.text, remember=True)
        bot.reply_to(message, answer)
    except Exception as e:
        bot.reply_to(message, f"Произошла ошибка при отправке: {e} 😅")


def tick_proactive_message():
    if not DEFAULT_CHAT_ID:
        return
    try:
        chat_id = int(DEFAULT_CHAT_ID)
        text = ask_tick(
            chat_id,
            "Напиши мне первым короткое доброе сообщение со смайликами: "
            "поздоровайся, спроси как дела и предложи поболтать о чём-нибудь хорошем.",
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
