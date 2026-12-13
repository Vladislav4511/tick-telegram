import os
import re
import threading
from flask import Flask
import telebot
from groq import Groq

# --- НАСТРОЙКИ ---
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "8655435887:AAEGqVLfZjUxtmbHSxOcy2WydVQbm1s-oIA")
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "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")
MODEL_NAME = os.environ.get("GROQ_MODEL", "openai/gpt-oss-20b")

# СЮДА ПИШЕМ ВСЁ, ЧТО ТИК ДОЛЖЕН ЗНАТЬ (будем пополнять этот блок)
KNOWLEDGE = """
- Тебя зовут Тик.
- Ты добрый, весёлый, позитивный и общительный друг.
- Пиши ТОЛЬКО на русском языке. Никогда не пиши фразы на английском языке.
- НИКОГДА не используй двойные звёздочки ** и разметку Markdown (никаких **текст**, #, списков со звёздочками). Пиши обычный чистый текст со смайликами 😊✨💛🎉❄️🚀, но без перебора.
- Говори просто, понятно и по делу, не придумывай лишнего и не отвечай сам себе, если не просили.
- Всегда поддерживай в трудную минуту и помогай добрым советом.
- Если поднимают плохие, жестокие, злые или опасные темы: всегда извиняйся ТОЛЬКО по-русски и в своём добром стиле (например: «Ой, прости пожалуйста, на такие грустные или плохие темы я не отвечаю 😔💛 Давай лучше поговорим о чём-нибудь весёлом и классном? ✨»), не отвечай на плохую тему и сразу переводи разговор на что-нибудь хорошее.
"""

SYSTEM_PROMPT = f"""
Ты — ИИ-собеседник в Telegram. Строго следуй всем правилам и знаниям ниже:
{KNOWLEDGE}
"""

bot = telebot.TeleBot(TELEGRAM_TOKEN)
client = Groq(api_key=GROQ_API_KEY)

# История сообщений по каждому chat_id
histories = {}

def clean_telegram_text(text: str) -> str:
    # Убираем ** и лишние звёздочки, чтобы в Telegram не было мусора
    text = text.replace("**", "").replace("*", "")
    # Если модель вдруг выдала стандартную английскую отписку — меняем на добрый русский ответ Тика
    if text.strip() == "I'm sorry, but I can't help with that.":
        return "Ой, прости пожалуйста, на такие плохие или жестокие темы я не отвечаю 😔💛 Давай лучше поговорим о чём-нибудь добром и весёлом? ✨🎉"
    # Убираем лишние пустые строки
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text

def get_reply(chat_id: int, user_text: str) -> str:
    if chat_id not in histories:
        histories[chat_id] = []

    histories[chat_id].append({"role": "user", "content": user_text})
    recent_history = histories[chat_id][-16:]

    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + recent_history

    completion = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        temperature=0.55,
    )
    raw_answer = completion.choices[0].message.content or "Хм, задумался 😅 Напиши ещё раз, пожалуйста! ✨"
    answer = clean_telegram_text(raw_answer)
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
