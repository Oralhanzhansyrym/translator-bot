import telebot
import sqlite3
import re
from deep_translator import GoogleTranslator
from datetime import datetime

TOKEN = "7844253595:AAEBdDSVSw9n_-G9OCqmxOWnCKaUXH7L2a4"
bot = telebot.TeleBot(TOKEN)

LANGUAGES = {
    "🇬🇧 Английский": "en",
    "🇷🇺 Русский": "ru",
    "🇩🇪 Немецкий": "de",
    "🇫🇷 Французский": "fr",
    "🇨🇳 Китайский": "zh-CN",
    "🇸🇦 Арабский": "ar",
    "🇪🇸 Испанский": "es",
    "🇰🇿 Казахский": "kk",
}

user_texts = {}

#база данных

def init_db():
    conn = sqlite3.connect("history.db")
    conn.execute("""CREATE TABLE IF NOT EXISTS history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        source TEXT,
        lang TEXT,
        result TEXT,
        date TEXT
    )""")
    conn.commit()
    conn.close()

def save(user_id, source, lang, result):
    conn = sqlite3.connect("history.db")
    conn.execute("INSERT INTO history VALUES (NULL,?,?,?,?,?)",
                 (user_id, source, lang, result, datetime.now().strftime("%d.%m %H:%M")))
    conn.commit()
    conn.close()

def get_history(user_id):
    conn = sqlite3.connect("history.db")
    rows = conn.execute(
        "SELECT source, lang, result, date FROM history WHERE user_id=? ORDER BY id DESC LIMIT 5",
        (user_id,)).fetchall()
    conn.close()
    return rows

#проверка текста

def is_valid(text):
    return bool(re.search(r'[a-zA-Zа-яА-ЯёЁәіңғүұқөһ]', text))

def is_meaningful(text):
    vowels = set("aeiouаеёиоуыэюяәіүұө")
    letters = [c for c in text.lower() if c.isalpha()]
    if len(letters) <= 3:
        return True
    vowel_count = sum(1 for c in letters if c in vowels)
    return vowel_count > 0 and (len(letters) - vowel_count) / vowel_count <= 6

#клавиатуры

def main_keyboard():
    kb = telebot.types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row("🌍 Перевести", "📋 История")
    kb.row("❓ Помощь", "🌐 Языки")
    return kb

def lang_keyboard():
    kb = telebot.types.InlineKeyboardMarkup(row_width=2)
    buttons = [telebot.types.InlineKeyboardButton(name, callback_data=code)
               for name, code in LANGUAGES.items()]
    kb.add(*buttons)
    kb.add(telebot.types.InlineKeyboardButton("❌ Отмена", callback_data="cancel"))
    return kb

#команды

@bot.message_handler(commands=["start"])
def start(msg):
    bot.send_message(msg.chat.id,
        f"👋 Привет, {msg.from_user.first_name}!\n\n"
        "Я бот-переводчик 🌍\n"
        "Просто напиши слово или фразу — я переведу на нужный язык.",
        reply_markup=main_keyboard())

@bot.message_handler(func=lambda m: m.text == "❓ Помощь")
def help_msg(msg):
    bot.send_message(msg.chat.id,
        "❓ Как пользоваться:\n\n"
        "1. Напиши любое слово или фразу\n"
        "2. Выбери язык перевода\n"
        "3. Получи результат!\n\n"
        "Кнопки меню:\n"
        "🌍 Перевести — начать перевод\n"
        "📋 История — последние 5 переводов\n"
        "🌐 Языки — список языков")

@bot.message_handler(func=lambda m: m.text == "🌐 Языки")
def languages_msg(msg):
    text = "🌐 Поддерживаемые языки:\n\n" + "\n".join(LANGUAGES.keys())
    bot.send_message(msg.chat.id, text)

@bot.message_handler(func=lambda m: m.text == "📋 История")
def history_msg(msg):
    rows = get_history(msg.chat.id)
    if not rows:
        bot.send_message(msg.chat.id, "📋 История пуста.")
        return
    text = "📋 Последние переводы:\n\n"
    for i, (source, lang, result, date) in enumerate(rows, 1):
        text += f"{i}. {source} → {result}\n   ({lang}, {date})\n\n"
    bot.send_message(msg.chat.id, text)

@bot.message_handler(func=lambda m: m.text == "🌍 Перевести")
def ask_text(msg):
    bot.send_message(msg.chat.id, "✏️ Напиши текст для перевода:")

#основной обработчик текста

@bot.message_handler(func=lambda m: True)
def handle_text(msg):
    text = msg.text.strip()

    if not text:
        bot.send_message(msg.chat.id, "⚠️ Пустое сообщение. Напиши слово или фразу.")
        return
    if len(text) > 500:
        bot.send_message(msg.chat.id, "⚠️ Слишком длинный текст (максимум 500 символов).")
        return
    if not is_valid(text):
        bot.send_message(msg.chat.id, "⚠️ Текст должен содержать буквы.")
        return
    if not is_meaningful(text):
        bot.send_message(msg.chat.id, "🤔 Похоже это случайный набор букв. Введи настоящее слово.")
        return

    user_texts[msg.chat.id] = text
    bot.send_message(msg.chat.id, f"📝 Текст: {text}\n\nНа какой язык перевести?",
                     reply_markup=lang_keyboard())

#выбор языка
@bot.callback_query_handler(func=lambda c: True)
def handle_lang(call):
    if call.data == "cancel":
        user_texts.pop(call.message.chat.id, None)
        bot.edit_message_text("❌ Отменено.", call.message.chat.id, call.message.message_id)
        return

    text = user_texts.get(call.message.chat.id)
    if not text:
        bot.edit_message_text("❌ Текст не найден. Напиши заново.", call.message.chat.id, call.message.message_id)
        return

    try:
        result = GoogleTranslator(source="auto", target=call.data).translate(text)
        if result.lower().strip() == text.lower().strip():
            bot.edit_message_text("⚠️ Слово не распознано. Попробуй другое.", call.message.chat.id, call.message.message_id)
            return
        lang_name = next(k for k, v in LANGUAGES.items() if v == call.data)
        save(call.message.chat.id, text, lang_name, result)
        bot.edit_message_text(
            f"✅ Перевод готов!\n\n"
            f"📝 {text}\n"
            f"🌍 {lang_name}\n"
            f"💬 {result}",
            call.message.chat.id, call.message.message_id)
    except Exception:
        bot.edit_message_text("❌ Ошибка перевода. Проверь интернет.", call.message.chat.id, call.message.message_id)

    user_texts.pop(call.message.chat.id, None)
    bot.answer_callback_query(call.id)

#запуск

init_db()
print("Бот запущен...")
bot.polling()
