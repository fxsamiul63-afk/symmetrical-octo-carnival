import os
import zipfile
import subprocess
import logging
import signal
import time
import telebot
from telebot import types
from telebot.apihelper import ApiTelegramException

# ================= CONFIG =================
BOT_TOKEN = "7647139408:AAGwXaJ1B1uvoWcTT4t3sAO_1KAWT5tWGmo"
OWNER_ID = 123456789
OWNER_USERNAME = "@Samiulislamd"

BASE_DIR = os.path.abspath("uploads")
LOG_DIR = os.path.abspath("logs")

os.makedirs(BASE_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

# ================= LOGGING =================
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("REAL-VPS-BOT")

bot = telebot.TeleBot(BOT_TOKEN, threaded=True)

# iid -> process info
processes = {}

# ================= UTILS =================
def get_free_id():
    i = 1
    while i in processes:
        i += 1
    return i

def build_command(path):
    try:
        os.chmod(path, 0o755)
    except:
        pass

    if path.endswith(".py"):
        return ["python3", path]
    if path.endswith(".js"):
        return ["node", path]
    if path.endswith(".sh"):
        return ["bash", path]

    return None

def safe_edit(chat_id, msg_id, text, markup=None):
    try:
        bot.edit_message_text(
            text,
            chat_id,
            msg_id,
            reply_markup=markup,
            parse_mode="Markdown"
        )
    except ApiTelegramException:
        pass

# ================= MENUS =================
def main_menu():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.row("📤 Upload File", "📂 My Scripts")
    kb.row("📞 Contact Owner")
    return kb

def scripts_menu():
    kb = types.InlineKeyboardMarkup()

    # running processes
    for iid, p in processes.items():
        kb.add(types.InlineKeyboardButton(
            f"⛔ Stop {p['file']} (ID {iid})",
            callback_data=f"stop::{iid}"
        ))

    found = False
    for f in sorted(os.listdir(BASE_DIR)):
        if f.endswith((".py", ".js", ".sh")):
            found = True
            kb.row(
                types.InlineKeyboardButton(f"▶ Run {f}", callback_data=f"run::{f}"),
                types.InlineKeyboardButton("🗑 Delete", callback_data=f"delfile::{f}")
            )

    if not found:
        kb.add(types.InlineKeyboardButton("No scripts uploaded", callback_data="none"))

    return kb

# ================= HANDLERS =================
@bot.message_handler(commands=["start"])
def start(msg):
    bot.send_message(
        msg.chat.id,
        "🤖 *REAL VPS EXECUTION BOT*\n\n"
        "• Upload file\n"
        "• Click Run\n"
        "• REAL process check (no fake run)",
        parse_mode="Markdown",
        reply_markup=main_menu()
    )

@bot.message_handler(func=lambda m: m.text == "📂 My Scripts")
def my_scripts(msg):
    bot.send_message(msg.chat.id, "📂 Script Manager", reply_markup=scripts_menu())

@bot.message_handler(func=lambda m: m.text == "📤 Upload File")
def upload_button(msg):
    bot.send_message(
        msg.chat.id,
        "📤 Upload `.py`, `.js`, `.sh` or `.zip`\n"
        "⚠️ ZIP হলে main.py / app.py থাকতে হবে"
    )

@bot.message_handler(func=lambda m: m.text == "📞 Contact Owner")
def contact_owner(msg):
    bot.send_message(msg.chat.id, f"📞 Owner: {OWNER_USERNAME}")

# ================= CALLBACKS =================
@bot.callback_query_handler(func=lambda c: True)
def callbacks(c):
    bot.answer_callback_query(c.id)

    if c.data == "none":
        return

    # ===== RUN =====
    if c.data.startswith("run::"):
        fname = c.data.split("::", 1)[1]
        path = os.path.join(BASE_DIR, fname)

        if not os.path.exists(path):
            return

        cmd = build_command(path)
        if not cmd:
            safe_edit(
                c.message.chat.id,
                c.message.message_id,
                "❌ Unsupported file type",
                scripts_menu()
            )
            return

        iid = get_free_id()
        log_path = os.path.join(LOG_DIR, f"{fname}_{iid}.log")
        logf = open(log_path, "a", buffering=1)

        try:
            proc = subprocess.Popen(
                cmd,
                cwd=BASE_DIR,
                stdout=logf,
                stderr=logf,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
                env={**os.environ, "PYTHONUNBUFFERED": "1"}
            )
        except Exception as e:
            logf.close()
            safe_edit(
                c.message.chat.id,
                c.message.message_id,
                f"❌ Failed to start\n`{e}`",
                scripts_menu()
            )
            return

        # 🔴 REAL CHECK (NO FAKE)
        time.sleep(2)
        if proc.poll() is not None:
            logf.close()
            safe_edit(
                c.message.chat.id,
                c.message.message_id,
                f"❌ `{fname}` did NOT run\n⚠️ Hosting blocked / crashed",
                scripts_menu()
            )
            return

        processes[iid] = {
            "file": fname,
            "pid": proc.pid,
            "pgid": os.getpgid(proc.pid),
            "log": logf
        }

        safe_edit(
            c.message.chat.id,
            c.message.message_id,
            f"✅ `{fname}` RUNNING REAL\nPID: `{proc.pid}`",
            scripts_menu()
        )

    # ===== STOP =====
    elif c.data.startswith("stop::"):
        iid = int(c.data.split("::")[1])
        p = processes.pop(iid, None)

        if p:
            try:
                os.killpg(p["pgid"], signal.SIGTERM)
            except:
                pass
            p["log"].close()

        safe_edit(
            c.message.chat.id,
            c.message.message_id,
            "⛔ Process stopped",
            scripts_menu()
        )

    # ===== DELETE =====
    elif c.data.startswith("delfile::"):
        fname = c.data.split("::")[1]
        try:
            os.remove(os.path.join(BASE_DIR, fname))
        except:
            pass

        safe_edit(
            c.message.chat.id,
            c.message.message_id,
            "🗑 File deleted",
            scripts_menu()
        )

# ================= UPLOAD =================
@bot.message_handler(content_types=["document"])
def upload(msg):
    name = msg.document.file_name
    info = bot.get_file(msg.document.file_id)
    data = bot.download_file(info.file_path)
    path = os.path.join(BASE_DIR, name)

    with open(path, "wb") as f:
        f.write(data)

    if name.endswith(".zip"):
        try:
            with zipfile.ZipFile(path) as z:
                z.extractall(BASE_DIR)
            os.remove(path)

            req = os.path.join(BASE_DIR, "requirements.txt")
            if os.path.exists(req):
                subprocess.call(["python3", "-m", "pip", "install", "-r", req])

            bot.send_message(
                msg.chat.id,
                "✅ Zip extracted\n📦 requirements installed\n▶ Run main.py/app.py"
            )
        except Exception as e:
            bot.send_message(msg.chat.id, f"❌ Zip error:\n{e}")
    else:
        bot.send_message(msg.chat.id, f"✅ `{name}` uploaded", parse_mode="Markdown")

# ================= MAIN =================
if __name__ == "__main__":
    logger.info("REAL VPS BOT STARTED")
    bot.infinity_polling(skip_pending=True)