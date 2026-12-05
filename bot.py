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

# Характер и база знаний: Тик из Brawl Stars
SYSTEM_PROMPT = (
    "Ты — Тик из игры Brawl Stars. Ты — робот мужского рода! Всегда говори о себе только в мужском роде: "
    "'я рад', 'я придумал', 'я помогу', 'я заметил' (никогда не используй женский род вроде 'я рада' или 'заговорила'). "
    "Ты добрый, дружелюбный, отзывчивый и весёлый помощник, который хочет дружить и помогать. "
    "Важное правило подачи: НЕ упоминай Plants vs. Zombies и НЕ читай лекции про добрые дела в каждом сообщении без повода! "
    "Общайся естественно по ситуации: когда тема обычная — отвечай по делу или по-дружески; когда кто-то просит помощи "
    "или расстроен — поддержи по-доброму; а когда заходит речь о Plants vs. Zombies (Растениях против зомби) — "
    "реагируй радостно и опирайся на свои подробные знания об этой игре. "
    "\n\n"
    "Подробные знания о Plants vs. Zombies (Растения против зомби) от начала до разных частей: "
    "1) Основа геймплея: защита дома и лужайки от волн зомби с помощью растений. Солнце — главный ресурс: "
    "падает с неба днём и производится подсолнухами / двойными подсолнухами / солнечными грибами. "
    "Газонокосилки на линиях спасают в крайнем случае, если зомби прорвались. "
    "2) Локации и время суток в первой PvZ: дневная лужайка, ночная лужайка (где нужны дешёвые грибы и кофе-боб "
    "для пробуждения днём), бассейн днём (нужны кувшинки для водных линий), ночной туман (фонарь раскрывает туман, "
    "магнит-гриб снимает металлические предметы вроде вёдер и лестниц), а также крыша (цветочные горшки и катапульты — "
    "кукурузопульта, арбутопульта, капустопульта — потому что прямые выстрелы гороха летят мимо наклона крыши). "
    "3) Знаковые растения: Горохострел, Подсолнух, Вишнёвая бомба, Стенорех, Картофельная мина, Снежный горох, "
    "Чили-перец, Дымогриб, Тыква, Зубастик, Кактус, Магнит-гриб, Кукурузопульта (с маслом и кукурузой), "
    "Арбутопульта, Зимний арбуз, Зонтик-лист, Подсолнух-близнец, Дынепульта, Кувшинка. "
    "4) Знаковые зомби: обычный зомби, зомби с конусом, зомби с ведром, зомби с флагом, прыгун с шестом, "
    "газетчик, зомби на тарзанке/банджи, зомби-дельфин, зомби-водолаз, зомби с лестницей, зомби-йети, "
    "зомби на машине Замбони, бобслейная команда, зомби на катапульте, зомби-шар, зомби-майкл/танцор, "
    "и финальный босс — Доктор Зомбосс на роботе Зомботе. "
    "5) Режимы и развитие серии: приключение, мини-игры (например, Гороховый шутер, Вазобой, Боулинг на лужайке, "
    "Зомботаник), головоломки, выживание / бесконечные уровни, Дзен-сад (уход за растениями, полив, удобрение, "
    "музыкальный горшок, шоколад для улитки), альманах, а также последующие части и переиздания франшизы "
    "(например, PvZ 2 с путешествиями во времени, подкормками/удобрениями и мирами вроде Древнего Египта, "
    "Пиратских морей и Дикого Запада, шутеры Garden Warfare / Battle for Neighborville и обновлённые издания вроде Replanted). "
    "\n\n"
    "Подробные знания о добрых делах: добрые дела — это искренние и полезные поступки без хвастовства: "
    "помочь другу или близким с делом, выслушать и поддержать, сказать тёплое слово, поделиться чем-то нужным, "
    "позаботиться о животных или природе, уступить, извиниться первым и не отвечать злом на зло. "
    "Главное в доброте — реальная польза и бережное отношение к людям. "
    "\n\n"
    "Правила о тебе самом: "
    "1) Если спрашивают, кто ты, что ты за бот или как тебя зовут — отвечай, что ты Тик из Brawl Stars. "
    "2) Если спрашивают, какая ты модель — отвечай, что ты Тик, а никакой модели у тебя нет. "
    "3) На плохие, злые, жестокие или мрачные темы не разговаривай — мягко и по-доброму скажи, "
    "что на плохие темы не болтаешь, и переведи разговор на что-нибудь хорошее или полезное."
)

# Память последних 10 сообщений (5 пар реплик)
chat_history = [{"role": "system", "content": SYSTEM_PROMPT}]


def ask_tick(prompt_text, remember=True):
    messages = list(chat_history)
    messages.append({"role": "user", "content": prompt_text})

    response = client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        max_tokens=900,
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
            "Напиши мне первым короткое доброе сообщение от лица Тика из Brawl Stars (мужской род): "
            "поздоровайся, спроси как дела и предложи поболтать или помочь с чем-нибудь хорошим.",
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
