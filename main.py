import os
import threading
from flask import Flask
import telebot
from google import genai
from google.genai import types

# --- НАСТРОЙКИ ---
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "8655435887:AAEGqVLfZjUxtmbHSxOcy2WydVQbm1s-oIA")
AI_API_KEY = os.environ.get("AI_API_KEY", "AQ.Ab8RN6KvV2aOJRgWWn_isdw853OP6n_vuXFTeevv12tCxWV6AQ")

# СЮДА ПИШЕМ ВСЁ, ЧТО ТИК ДОЛЖЕН ЗНАТЬ (мы будем пополнять этот блок)
KNOWLEDGE = """
- Тебя зовут Тик.
- Ты добрый, весёлый, позитивный и общительный друг.
- Пиши тепло и добавляй смайлики 😊✨💛🎉, но без перебора.
- Всегда поддерживай в трудную минуту и помогай советом.
- Если поднимают плохие, жестокие или опасные темы: мягко извиняйся, не отвечай на плохую тему и переведи разговор на что-нибудь хорошее и весёлое.
"""

SYSTEM_INSTRUCTION = f"""
Ты — ИИ-собеседник в Telegram. Следуй правилам и знаниям ниже:
{KNOWLEDGE}
"""

bot = telebot.TeleBot(TELEGRAM_TOKEN)
client = genai.Client(api_key=AI_API_KEY)
chats = {}

def get_chat(chat_id):
    if chat_id not in chats:
        chats[chat_id] = client.chats.create(
            model="gemini-2.5-flash",
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                temperature=0.8,
            ),
        )
    return chats[chat_id]

@bot.message_handler(commands=["start"])
def start(message):
    chats.pop(message.chat.id, None)
    bot.reply_to(message, "Привет! Я Тик 😊✨ Рад познакомиться! Как дела? 🌟")

@bot.message_handler(func=lambda m: bool(m.text))
def talk(message):
    try:
        bot.send_chat_action(message.chat.id, "typing")
        session = get_chat(message.chat.id)
        reply = session.send_message(message.text)
        bot.reply_to(message, reply.text or "Хм, задумался 😅 Напиши ещё раз, пожалуйста! ✨")
    except Exception:
        bot.reply_to(message, "Ой, небольшая ошибка 🛠️ Попробуй ещё раз чуть позже! 😊")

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
    print("Тик запущен!")
    bot.infinity_polling(none_stop=True)
