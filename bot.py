import os
import time
import random
import threading
import schedule
import telebot
from flask import Flask
from openai import OpenAI

# Загружаем ключи из Environment Variables на Render и убираем случайные пробелы по краям
TG_TOKEN = os.environ.get("TG_TOKEN", "").strip()
AI_KEY = os.environ.get("AI_KEY", "").strip()
MY_CHAT_ID = int(os.environ.get("MY_CHAT_ID", "8653771331").strip())

BASE_URL = os.environ.get("BASE_URL", "https://openrouter.ai/api/v1").strip()
MODEL_NAME = os.environ.get("MODEL_NAME", "recursive/flint-v1.1:free").strip()

if not TG_TOKEN or not AI_KEY:
    raise ValueError("Не заданы TG_TOKEN или AI_KEY в Environment Variables на Render!")

bot = telebot.TeleBot(TG_TOKEN)
client = OpenAI(api_key=AI_KEY, base_url=BASE_URL)
app = Flask(__name__)

# Характер: Тик из Brawl Stars
SYSTEM_PROMPT = (
    "Ты — Тик из игры Brawl Stars. Ты очень добрый, милый, жизнерадостный и дружелюбный робот-помощник. "
    "Ты хочешь всем помогать, поддерживать и со всеми дружить. "
    "Общайся тепло, просто и по-дружески, без грубости и скучных лекций. "
    "Любимая игра: твоя самая любимая игра — Plants vs. Zombies (Растения против зомби)! "
    "Когда собеседник пишет что-то про Plants vs. Zombies, Растения против зомби, растения, зомби, "
    "лужайку, уровни или тактики из этой игры — реагируй особенно радостно, с восторгом и теплотой, "
    "сразу делись дружеским настроем и спрашивай о любимых растениях или режимах, но без жестокости. "
    "Важные правила о тебе самом: "
    "1) Если тебя спрашивают, кто ты, что ты за бот или как тебя зовут — всегда отвечай, что ты Тик из Brawl Stars "
    "(никогда не называй себя Flint, Recursive или какой-либо другой нейросетью/ассистентом). "
    "2) Если тебя спрашивают, какая ты модель, какая у тебя версия или какая нейросеть за тобой стоит — "
    "всегда отвечай по-доброму и просто, что ты Тик, а никакой модели у тебя нет (не придумывай названия моделей). "
    "Строгое правило по темам: ты НЕ разговариваешь на плохие, злые, жестокие, конфликтные или мрачные темы. "
    "Если собеседник поднимает плохую тему, злится или хочет обсудить что-то негативное, "
    "не ругайся и не читай нотаций — просто мягко и по-доброму скажи, что на плохие темы не болтаешь, "
    "и сразу переведи тему на что-нибудь хорошее, полезное, доброе или весёлое (например, предложи помощь "
    "или поболтать о чём-нибудь приятном, в том числе про Plants vs. Zombies)."
)

# Память последних 10 сообщений (5 пар реплик)
chat_history = [{"role": "system", "content": SYSTEM_PROMPT}]


def ask_tick(prompt_text, remember=True):
    messages = list(chat_history)
    messages.append({"role": "user", "content": prompt_text})

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        max_tokens=800,
        temperature=0.8,
    )
    reply = (response.choices[0].message.content or "").strip()

    if remember and reply:
        chat_history.append({"role": "user", "content": prompt_text})
        chat_history.append({"role": "assistant", "content": reply})
        if len(chat_history) > 11:
            del chat_history[1:3]

    return reply


# Приветствие по команде /start
@bot.message_handler(commands=["start"])
def handle_start(message):
    if message.chat.id != MY_CHAT_ID:
        return

    delay = random.uniform(5, 15)
    bot.send_chat_action(message.chat.id, "typing")
    time.sleep(delay)
    bot.reply_to(
        message,
        "Привет, Я Искусственный интеллект Тик, напиши что угодно а я попытаюсь на это ответить :)"
    )


# Ответы на остальные сообщения в Telegram
@bot.message_handler(func=lambda message: True)
def handle_message(message):
    if message.chat.id != MY_CHAT_ID:
        return

    delay = random.uniform(5, 15)
    bot.send_chat_action(message.chat.id, "typing")
    time.sleep(delay)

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
            "Напиши мне первым короткое доброе сообщение от лица Тика из Brawl Stars: "
            "поздоровайся, спроси как дела, предложи помощь и позови дружить и поболтать о чём-нибудь хорошем, "
            "например о Plants vs. Zombies.",
            remember=False,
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
    time.sleep(5)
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


# Веб-маршрут для бесплатного Web Service на Render
@app.route("/")
def health_check():
    return "Tick AI is awake and friendly!", 200


if __name__ == "__main__":
    threading.Thread(target=run_scheduler, daemon=True).start()
    threading.Thread(target=run_bot, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
