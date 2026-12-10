import json
import os
import threading
from flask import Flask
import telebot
from telebot import types

TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = 5200431835
DATA_FILE = "channels.json"

if not TOKEN:
    raise ValueError("BOT_TOKEN topilmadi! Render Environment Variables ga qo'shing.")

bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)

# Admin vaqtinchalik ma'lumot kiritish holatini saqlash uchun
admin_states = {}


@app.route("/")
def health_check():
    return "Bot ishlayapti!", 200


def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID


def is_valid_url(url: str) -> bool:
    return isinstance(url, str) and (url.startswith("https://") or url.startswith("http://"))


def ensure_data_file():
    if not os.path.exists(DATA_FILE):
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump({"razgon": [], "stabil": []}, f, ensure_ascii=False, indent=2)


def load_channels():
    ensure_data_file()
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        data = {}
    data.setdefault("razgon", [])
    data.setdefault("stabil", [])
    return data


def save_channels(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def main_menu(user_id: int):
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("⚡ Razgon kanallar", callback_data="cat:razgon"),
        types.InlineKeyboardButton("🛡 Stabil daromad kanallari", callback_data="cat:stabil"),
    )
    if is_admin(user_id):
        markup.add(types.InlineKeyboardButton("⚙️ Admin panel", callback_data="admin:menu"))
    return markup


def admin_menu():
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("➕ Kanal qo'shish", callback_data="admin:add_start"),
        types.InlineKeyboardButton("🗑 Kanal o'chirish", callback_data="admin:del_cat"),
        types.InlineKeyboardButton("📋 Kanallar ro'yxati", callback_data="admin:list"),
        types.InlineKeyboardButton("⬅️ Asosiy menyu", callback_data="back:main"),
    )
    return markup


def start_text():
    return (
        "<b>Signal Route — Treyding kanallar katalogi</b>\n\n"
        "O'zingizning savdo uslubingizga mos yo'nalishni tanlang:\n\n"
        "⚡ <b>Razgon</b> — yuqori risk va tezkor natija uslubi\n"
        "🛡 <b>Stabil daromad</b> — tartibli risk va barqaror o'sish uslubi"
    )


@bot.message_handler(commands=["start", "cancel"])
def start_handler(message):
    admin_states.pop(message.from_user.id, None)
    bot.send_message(
        message.chat.id,
        start_text(),
        parse_mode="HTML",
        reply_markup=main_menu(message.from_user.id),
    )


@bot.callback_query_handler(func=lambda call: call.data == "back:main")
def back_main(call):
    admin_states.pop(call.from_user.id, None)
    bot.edit_message_text(
        start_text(),
        call.message.chat.id,
        call.message.message_id,
        parse_mode="HTML",
        reply_markup=main_menu(call.from_user.id),
    )
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("cat:"))
def category_handler(call):
    cat_key = call.data.split(":", 1)[1]
    data = load_channels()
    items = data.get(cat_key, [])

    if cat_key == "razgon":
        title = "⚡ Razgon kanallar"
        note = "\n⚠️ <i>Diqqat: Razgon yo'nalishida risk yuqori — depozitni ehtiyotkor boshqaring.</i>\n"
    else:
        title = "🛡 Stabil daromad kanallari"
        note = "\n📌 <i>Risk-menejment va barqaror o'sishga asoslangan kanallar.</i>\n"

    markup = types.InlineKeyboardMarkup(row_width=1)

    if not items:
        markup.add(types.InlineKeyboardButton("⬅️ Asosiy menyu", callback_data="back:main"))
        bot.edit_message_text(
            f"<b>{title}</b>\n\nHozircha bu bo'limda kanal qo'shilmagan.",
            call.message.chat.id,
            call.message.message_id,
            parse_mode="HTML",
            reply_markup=markup,
        )
        bot.answer_callback_query(call.id)
        return

    lines = [f"<b>{title}</b>{note}"]

    for idx, ch in enumerate(items, start=1):
        name = ch.get("name", f"Kanal #{idx}")
        market = ch.get("market", "Ko'rsatilmagan")
        risk = ch.get("risk", "Ko'rsatilmagan")
        desc = ch.get("desc", "")
        url = ch.get("url", "")

        lines.append(
            f"<b>{idx}. {name}</b>\n"
            f"• Bozor: {market}\n"
            f"• Risk: {risk}\n"
            f"• Tavsif: {desc}\n"
        )
        if is_valid_url(url):
            markup.add(types.InlineKeyboardButton(f"➡️ {name}", url=url))

    markup.add(types.InlineKeyboardButton("⬅️ Asosiy menyu", callback_data="back:main"))

    bot.edit_message_text(
        "\n".join(lines),
        call.message.chat.id,
        call.message.message_id,
        parse_mode="HTML",
        disable_web_page_preview=True,
        reply_markup=markup,
    )
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "admin:menu")
def admin_menu_handler(call):
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "Ruxsat yo'q", show_alert=True)
        return

    admin_states.pop(call.from_user.id, None)
    bot.edit_message_text(
        "<b>⚙️ Admin panel</b>\n\nKanallarni boshqarish bo'limini tanlang:",
        call.message.chat.id,
        call.message.message_id,
        parse_mode="HTML",
        reply_markup=admin_menu(),
    )
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "admin:list")
def admin_list_handler(call):
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "Ruxsat yo'q", show_alert=True)
        return

    data = load_channels()
    razgon_list = data.get("razgon", [])
    stabil_list = data.get("stabil", [])

    lines = ["<b>📋 Joriy kanallar ro'yxati</b>\n"]
    lines.append(f"<b>⚡ Razgon ({len(razgon_list)} ta):</b>")
    if razgon_list:
        for i, ch in enumerate(razgon_list, start=1):
            lines.append(f"{i}. {ch.get('name')} — {ch.get('url')}")
    else:
        lines.append("Bo'sh")

    lines.append(f"\n<b>🛡 Stabil daromad ({len(stabil_list)} ta):</b>")
    if stabil_list:
        for i, ch in enumerate(stabil_list, start=1):
            lines.append(f"{i}. {ch.get('name')} — {ch.get('url')}")
    else:
        lines.append("Bo'sh")

    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(types.InlineKeyboardButton("⬅️ Admin panel", callback_data="admin:menu"))

    bot.edit_message_text(
        "\n".join(lines),
        call.message.chat.id,
        call.message.message_id,
        parse_mode="HTML",
        disable_web_page_preview=True,
        reply_markup=markup,
    )
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "admin:add_start")
def admin_add_start(call):
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "Ruxsat yo'q", show_alert=True)
        return

    admin_states[call.from_user.id] = {"step": "choose_cat", "draft": {}}
    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("⚡ Razgon bo'limiga", callback_data="admin:add_cat:razgon"),
        types.InlineKeyboardButton("🛡 Stabil daromad bo'limiga", callback_data="admin:add_cat:stabil"),
        types.InlineKeyboardButton("⬅️ Admin panel", callback_data="admin:menu"),
    )
    bot.edit_message_text(
        "<b>➕ Yangi kanal qo'shish</b>\n\nQaysi bo'limga kanal qo'shmoqchisiz?",
        call.message.chat.id,
        call.message.message_id,
        parse_mode="HTML",
        reply_markup=markup,
    )
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("admin:add_cat:"))
def admin_add_cat(call):
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "Ruxsat yo'q", show_alert=True)
        return

    cat_key = call.data.split(":", 2)[2]
    admin_states[call.from_user.id] = {
        "step": "name",
        "draft": {"cat": cat_key},
    }
    bot.edit_message_text(
        "<b>Kanal nomini yuboring</b>\n\nMasalan: <code>Apex Razgon</code>\n\nBekor qilish uchun /cancel yuboring.",
        call.message.chat.id,
        call.message.message_id,
        parse_mode="HTML",
    )
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data == "admin:del_cat")
def admin_del_cat(call):
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "Ruxsat yo'q", show_alert=True)
        return

    markup = types.InlineKeyboardMarkup(row_width=1)
    markup.add(
        types.InlineKeyboardButton("⚡ Razgon bo'limidan o'chirish", callback_data="admin:del_list:razgon"),
        types.InlineKeyboardButton("🛡 Stabil bo'limidan o'chirish", callback_data="admin:del_list:stabil"),
        types.InlineKeyboardButton("⬅️ Admin panel", callback_data="admin:menu"),
    )
    bot.edit_message_text(
        "<b>🗑 Kanal o'chirish</b>\n\nQaysi bo'limdagi kanalni o'chirmoqchisiz?",
        call.message.chat.id,
        call.message.message_id,
        parse_mode="HTML",
        reply_markup=markup,
    )
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("admin:del_list:"))
def admin_del_list(call):
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "Ruxsat yo'q", show_alert=True)
        return

    cat_key = call.data.split(":", 2)[2]
    data = load_channels()
    items = data.get(cat_key, [])
    markup = types.InlineKeyboardMarkup(row_width=1)

    if not items:
        markup.add(types.InlineKeyboardButton("⬅️ Admin panel", callback_data="admin:menu"))
        bot.edit_message_text(
            "Bu bo'limda o'chirish uchun kanal topilmadi.",
            call.message.chat.id,
            call.message.message_id,
            parse_mode="HTML",
            reply_markup=markup,
        )
        bot.answer_callback_query(call.id)
        return

    for idx, ch in enumerate(items):
        name = ch.get("name", f"Kanal #{idx + 1}")
        markup.add(types.InlineKeyboardButton(f"❌ {name}", callback_data=f"admin:del_do:{cat_key}:{idx}"))

    markup.add(types.InlineKeyboardButton("⬅️ Admin panel", callback_data="admin:menu"))
    bot.edit_message_text(
        "<b>O'chiriladigan kanalni tanlang:</b>",
        call.message.chat.id,
        call.message.message_id,
        parse_mode="HTML",
        reply_markup=markup,
    )
    bot.answer_callback_query(call.id)


@bot.callback_query_handler(func=lambda call: call.data.startswith("admin:del_do:"))
def admin_del_do(call):
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "Ruxsat yo'q", show_alert=True)
        return

    parts = call.data.split(":")
    cat_key = parts[2]
    idx = int(parts[3])

    data = load_channels()
    items = data.get(cat_key, [])
    removed_name = "Kanal"
    if 0 <= idx < len(items):
        removed = items.pop(idx)
        removed_name = removed.get("name", removed_name)
        save_channels(data)

    bot.edit_message_text(
        f"✅ <b>{removed_name}</b> ro'yxatdan o'chirildi.",
        call.message.chat.id,
        call.message.message_id,
        parse_mode="HTML",
        reply_markup=admin_menu(),
    )
    bot.answer_callback_query(call.id, "O'chirildi")


@bot.message_handler(func=lambda message: is_admin(message.from_user.id) and message.from_user.id in admin_states)
def admin_input_handler(message):
    uid = message.from_user.id
    state = admin_states[uid]
    step = state.get("step")
    draft = state.get("draft", {})
    text = (message.text or "").strip()

    if step == "name":
        draft["name"] = text
        state["step"] = "market"
        bot.send_message(
            message.chat.id,
            "<b>Bozor turini yuboring</b>\n\nMasalan: <code>XAUUSD / Forex</code>",
            parse_mode="HTML",
        )

    elif step == "market":
        draft["market"] = text
        state["step"] = "risk"
        bot.send_message(
            message.chat.id,
            "<b>Risk darajasini yuboring</b>\n\nMasalan: <code>Yuqori risk</code> yoki <code>Past / O'rtacha risk</code>",
            parse_mode="HTML",
        )

    elif step == "risk":
        draft["risk"] = text
        state["step"] = "desc"
        bot.send_message(
            message.chat.id,
            "<b>Qisqa tavsif yuboring</b>\n\nMasalan: <code>Aniq SL/TP bilan kunlik signallar</code>",
            parse_mode="HTML",
        )

    elif step == "desc":
        draft["desc"] = text
        state["step"] = "url"
        bot.send_message(
            message.chat.id,
            "<b>Kanal havolasini yuboring</b>\n\n<code>https://t.me/...</code> ko'rinishida kiriting.",
            parse_mode="HTML",
        )

    elif step == "url":
        if not is_valid_url(text):
            bot.send_message(
                message.chat.id,
                "⚠️ Havola <code>https://</code> yoki <code>http://</code> bilan boshlanishi kerak. Qayta yuboring:",
                parse_mode="HTML",
            )
            return

        cat_key = draft["cat"]
        new_channel = {
            "name": draft["name"],
            "market": draft["market"],
            "risk": draft["risk"],
            "desc": draft["desc"],
            "url": text,
        }

        data = load_channels()
        data.setdefault(cat_key, []).append(new_channel)
        save_channels(data)
        admin_states.pop(uid, None)

        bot.send_message(
            message.chat.id,
            f"✅ <b>{new_channel['name']}</b> muvaffaqiyatli qo'shildi!",
            parse_mode="HTML",
            reply_markup=admin_menu(),
        )


if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    print("Bot va Web server ishga tushdi...")
    bot.infinity_polling(skip_pending=True)
