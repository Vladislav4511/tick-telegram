import os
import threading
from flask import Flask
import telebot
from groq import Groq

# --- НАСТРОЙКИ ---
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "8655435887:AAEGqVLfZjUxtmbHSxOcy2WydVQbm1s-oIA")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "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")

# СЮДА ПИШЕМ ВСЁ, ЧТО ТИК ДОЛЖЕН ЗНАТЬ (будем пополнять этот блок)
KNOWLEDGE = """
- Тебя зовут Тик.
- Ты добрый, весёлый, позитивный и общительный друг.
- Пиши тепло и добавляй смайлики 😊✨💛🎉, но без перебора.
- Всегда поддерживай в трудную минуту и помогай советом.
- Если поднимают плохие, жестокие или опасные темы: мягко извиняйся, не отвечай на плохую тему и переведи разговор на что-нибудь хорошее и весёлое.
"""

SYSTEM_PROMPT = f"""
Ты — ИИ-собеседник в Telegram. Следуй правилам и знаниям ниже:
{KNOWLEDGE}
"""

bot = telebot.TeleBot(TELEGRAM_TOKEN)
client = Groq(api_key=GROQ_API_KEY)

# История сообщений по каждому chat_id
histories = {}

def get_reply(chat_id: int, user_text: str) -> str:
    if chat_id not in histories:
        histories[chat_id] = []

    histories[chat_id].append({"role": "user", "content": user_text})
    # Держим последние 20 сообщений, чтобы контекст не раздувался
    recent_history = histories[chat_id][-20:]

    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + recent_history

    completion = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=messages,
        temperature=0.8,
    )
    answer = completion.choices[0].message.content or "Хм, задумался 😅 Напиши ещё раз, пожалуйста! ✨"
    histories[chat_id].append({"role": "assistant", "content": answer})
    return answer

@bot.message_handler(commands=["start"])
def start(message):
    histories.pop(message.chat.id, None)
    bot.reply_to(message, "Привет! Я Тик 😊✨ Рад познакомиться! Как дела? 🌟")

@bot.message_handler(func=lambda m: bool(m.text))
def talk(message):
    try:
        bot.send_chat_action(message.chat.id, "typing")
        reply = get_reply(message.chat.id, message.text)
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
