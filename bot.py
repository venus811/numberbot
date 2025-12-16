import telebot, json, re
import phonenumbers
import pycountry
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

# ================= CONFIG =================
BOT_TOKEN = "8038857490:AAFNKYO6kqrjgD-Snunr3NG4_F30dxnlGXI"
ADMIN_ID = 8007849561
DATA_FILE = "numbers.json"
MAP_FILE = "number_user_map.json"
OTP_GROUP_ID = -1003538429542
OTP_GROUP_URL = "https://t.me/otpdaykh"
# =========================================

bot = telebot.TeleBot(BOT_TOKEN)
user_last_msg = {}

# ---------- File helpers ----------
def load(file):
    try:
        with open(file, "r") as f:
            return json.load(f)
    except:
        return {}

def save(file, data):
    with open(file, "w") as f:
        json.dump(data, f, indent=2)

# ---------- Utils ----------
def normalize(n):
    return re.sub(r"\D", "", n)

def detect_country(number):
    pn = phonenumbers.parse("+" + number)
    return phonenumbers.region_code_for_number(pn)

def country_info(region):
    c = pycountry.countries.get(alpha_2=region)
    name = c.name if c else region
    flag = "".join(chr(127397 + ord(x)) for x in region)
    return name, flag

# ---------- Remove assigned number ----------
def remove_user_number(user_id):
    mapping = load(MAP_FILE)
    mapping = {n: u for n, u in mapping.items() if u != user_id}
    save(MAP_FILE, mapping)

# ---------- Country Menu ----------
def send_country_menu(chat):
    data = load(DATA_FILE)
    kb = InlineKeyboardMarkup(row_width=2)

    for r, nums in data.items():
        if nums:
            name, flag = country_info(r)
            kb.add(InlineKeyboardButton(f"{flag} {name}", callback_data=r))

    kb.add(InlineKeyboardButton("❌ Close", callback_data="close"))

    try:
        if chat in user_last_msg:
            bot.delete_message(chat, user_last_msg[chat])
    except:
        pass

    msg = bot.send_message(chat, "🌍 Country select করো:", reply_markup=kb)
    user_last_msg[chat] = msg.message_id

# ---------- Start ----------
@bot.message_handler(commands=["start"])
def start(m):
    send_country_menu(m.chat.id)

# ---------- Callback ----------
@bot.callback_query_handler(func=lambda c: True)
def handle(c):
    chat = c.message.chat.id
    data = c.data
    numbers = load(DATA_FILE)
    mapping = load(MAP_FILE)

    if data == "close":
        bot.delete_message(chat, c.message.message_id)
        return

    if data == "menu":
        send_country_menu(chat)
        return

    if data.startswith("change_"):
        remove_user_number(chat)
        data = data.replace("change_", "")

    if data not in numbers or not numbers[data]:
        send_country_menu(chat)
        return

    number = numbers[data].pop(0)
    save(DATA_FILE, numbers)

    number = normalize(number)
    mapping[number] = chat
    save(MAP_FILE, mapping)

    name, flag = country_info(data)

    text = (
        "✅ <b>Number Assigned Successfully!</b>\n\n"
        f"🌍 <b>Country:</b> {flag} {name}\n"
        f"📞 <b>Number:</b> <code>{number}</code>\n\n"
        "👉 এই নাম্বারের OTP এলে এখানে অটো পাঠানো হবে।"
    )

    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("🔁 Change Number", callback_data=f"change_{data}"),
        InlineKeyboardButton("🏠 Main Menu", callback_data="menu")
    )
    kb.add(InlineKeyboardButton("🔐 OTP Group", url=OTP_GROUP_URL))

    bot.send_message(chat, text, reply_markup=kb, parse_mode="HTML")

# ---------- OTP LISTENER ----------
@bot.message_handler(func=lambda m: m.chat.id == OTP_GROUP_ID)
def otp_listener(m):
    text = m.text or ""
    match = re.search(r"(\d{6,15}).*?(\d{4,8})", text)
    if not match:
        return

    number = normalize(match.group(1))
    otp = match.group(2)

    mapping = load(MAP_FILE)
    if number not in mapping:
        return

    bot.send_message(
        mapping[number],
        f"🔐 <b>OTP Received</b>\n\n"
        f"📞 Number: <code>{number}</code>\n"
        f"🔑 OTP: <code>{otp}</code>",
        parse_mode="HTML"
    )

# ---------- ADMIN: ADD MANY ----------
@bot.message_handler(commands=["addmany"])
def add_many(m):
    if m.from_user.id != ADMIN_ID:
        return

    parts = m.text.split()
    if len(parts) < 2:
        bot.reply_to(m, "❌ Use:\n/addmany number1 number2")
        return

    numbers = load(DATA_FILE)
    added = 0

    for raw in parts[1:]:
        num = normalize(raw)
        try:
            region = detect_country(num)
        except:
            continue

        numbers.setdefault(region, [])
        if num not in numbers[region]:
            numbers[region].append(num)
            added += 1

    save(DATA_FILE, numbers)
    bot.reply_to(m, f"✅ {added} numbers added")

# ---------- ADMIN: DELETE MANY ----------
@bot.message_handler(commands=["deletemany"])
def delete_many(m):
    if m.from_user.id != ADMIN_ID:
        return

    parts = m.text.split()
    if len(parts) < 2:
        bot.reply_to(m, "❌ Use:\n/deletemany number1 number2")
        return

    numbers = load(DATA_FILE)
    mapping = load(MAP_FILE)
    targets = [normalize(x) for x in parts[1:]]

    deleted = 0

    for r in numbers:
        new = []
        for n in numbers[r]:
            if normalize(n) in targets:
                deleted += 1
            else:
                new.append(n)
        numbers[r] = new

    for n in targets:
        if n in mapping:
            del mapping[n]
            deleted += 1

    save(DATA_FILE, numbers)
    save(MAP_FILE, mapping)

    bot.reply_to(m, f"🗑️ {deleted} numbers deleted")

# ---------- RUN ----------
print("✅ BOT RUNNING (FINAL STABLE VERSION)")
bot.infinity_polling()
