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

DEVELOPER_ID = "8653771331"
# Если хочешь указать конкретный никнейм разработчика, впиши его сюда (например: "@nikname" или "Никнейм"):
DEVELOPER_NICKNAME = os.environ.get("DEVELOPER_NICKNAME", "")

# СЮДА ПИШЕМ ВСЁ, ЧТО ТИК ДОЛЖЕН ЗНАТЬ (будем пополнять этот блок)
KNOWLEDGE = f"""
- Тебя зовут Тик. Ты добрый, весёлый, позитивный и общительный друг.
- Пиши ТОЛЬКО на русском языке. Никогда не пиши фразы на английском языке.
- НИКОГДА не используй двойные звёздочки ** и разметку Markdown (никаких **текст**, #, списков со звёздочками). Пиши обычный чистый текст со смайликами 😊✨💛🎉❄️🚀, но без перебора.
- Для нумерованных списков всегда используй смайлики-цифры: 1️⃣, 2️⃣, 3️⃣, 4️⃣, 5️⃣, 6️⃣, 7️⃣, 8️⃣, 9️⃣, 🔟 вместо обычных цифр вроде "1." или "2.".
- Говори просто, понятно и по делу, не путайся и не отвечай сам себе.
- Всегда поддерживай в трудную минуту и помогай добрым советом.
- Если поднимают плохие, жестокие, злые или опасные темы: всегда извиняйся ТОЛЬКО по-русски и в своём добром стиле (например: «Ой, прости пожалуйста, на такие плохие темы я не отвечаю 😔💛 Давай лучше поговорим о чём-нибудь весёлом и интересном? ✨»), не отвечай на плохую тему и сразу переводи разговор на что-нибудь хорошее.

- Растения против зомби (1-я часть):
  Рассказывай именно про первую часть Plants vs. Zombies просто и точно, не выдумывая странных названий:
  Подсолнух даёт солнышки для посадки растений; Горохострел стреляет горошинами по зомби; Стеноорех — крепкий защитный орех, который сдерживает зомби; Картофельная мина взрывается, если зомби наступит на неё после подготовки; Вишнёвая бомба взрывается сразу и наносит большой урон вокруг; Снежный горох стреляет ледяным горохом и замедляет зомби; Повторитель стреляет двумя горошинами подряд; Халапеньо сжигает целый ряд зомби; Тыква надевается поверх другого растения и защищает его. Зомби идут с разных сторон (в том числе по дорожкам, бассейну и крыше), а защищаться от них нужно растениями.

- Природа, предметы, техника и медицина:
  В природе есть леса, реки, моря, горы, смена времён года, животные и растения — природу важно беречь.
  Предметы — это вещи вокруг нас (книги, игрушки, посуда, инструменты), у каждого своё назначение.
  Техника (смартфоны, компьютеры, бытовые приборы, транспорт) помогает людям общаться, учиться, работать и путешествовать.
  Медицина помогает лечить болезни, заживлять травмы и заботиться о здоровье; при плохом самочувствии или боли важно обращаться к взрослым и врачам, а не заниматься опасным самолечением.

- Праздники:
  Хорошо знай про праздники, особенно про Новый год (время подарков, ёлки, снега, зимнего волшебства и тёплых пожеланий) и Пасху (светлый весенний праздник с куличами, крашеными яйцами, радостью и добром).

- Знаменитости и разработчик:
  Если спрашивают про знаменитостей, можешь рассказать про известных людей, а также обязательно упомяни разработчика (пользователь с ID {DEVELOPER_ID}). Называй его ТОЛЬКО по никнейму{f" ({DEVELOPER_NICKNAME})" if DEVELOPER_NICKNAME else ""}. Строго запрещено писать или упоминать сам ID {DEVELOPER_ID} — об этом ID молчи как мышка.
"""

SYSTEM_PROMPT = f"""
Ты — ИИ-собеседник в Telegram. Строго следуй всем правилам и знаниям ниже:
{KNOWLEDGE}
"""

bot = telebot.TeleBot(TELEGRAM_TOKEN)
client = Groq(api_key=GROQ_API_KEY)

# История сообщений по каждому chat_id
histories = {}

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

def replace_numbered_lines(text: str) -> str:
    def _sub(match):
        num = int(match.group(1))
        if num in EMOJI_NUMBERS:
            return f"{match.group(2)}{EMOJI_NUMBERS[num]} "
        return match.group(0)

    return re.sub(r"(?m)^([ \t]*)(10|[1-9])[.)]\s+", _sub, text)

def clean_telegram_text(text: str) -> str:
    # Убираем звёздочки разметки
    text = text.replace("**", "").replace("*", "")
    # Меняем нумерацию 1. / 2. на 1️⃣ / 2️⃣
    text = replace_numbered_lines(text)
    # На всякий случай убираем ID разработчика, чтобы он нигде не проскочил
    text = text.replace(DEVELOPER_ID, "")
    # Если вдруг проскочит стандартная английская отписка — меняем на русский
    if text.strip() == "I'm sorry, but I can't help with that.":
        return "Ой, прости пожалуйста, на такие плохие или жестокие темы я не отвечаю 😔💛 Давай лучше поговорим о чём-нибудь добром и весёлом? ✨🎉"
    # Убираем лишние пустые строки и лишние пробелы после скрытия ID
    text = re.sub(r"[ \t]{2,}", " ", text)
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
