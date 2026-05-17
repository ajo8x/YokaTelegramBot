import telebot, json, threading, difflib, re
from telebot import types

# ─── Config ──────── make sure to fill these in before running the bot! ─────────────────────────
TOKEN       = ""
CHANNEL     = ""
CHANNEL_ID  = ""
ADMIN_ID    = ""
STORE_PATH  = "media_store.json"
FORWARD_LOG = "forward_log.json"

bot = telebot.TeleBot(TOKEN)
_lock = threading.Lock()

# ─── JSON Helpers ───────────────────────────────────────────────────────
def load_json(path):
    try:
        with _lock:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception as e:
        print(f"Error loading {path}: {e}")
        return {}
def save_json(path, data):
    with _lock, open(path, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=2)

# ─── Media Store Access ─────────────────────────────────────────────────
def get_all_titles():
    store = load_json(STORE_PATH)
    return list(store.get("media", {})) + list(store.get("aliases", {}))

def get_message_id(key):
    store = load_json(STORE_PATH)
    real = store.get("aliases", {}).get(key, key)
    return store.get("media", {}).get(real)

def add_title(title, msg_id):
    store = load_json(STORE_PATH)
    store.setdefault("media", {})[title] = msg_id
    save_json(STORE_PATH, store)

def add_alias(alias, title):
    store = load_json(STORE_PATH)
    if title in store.get("media", {}):
        store.setdefault("aliases", {})[alias] = title
        save_json(STORE_PATH, store)
def get_all_parts(query):
    query = normalize(query)
    store = load_json(STORE_PATH)
    media = store.get("media", {})
    aliases = store.get("aliases", {})

    # Resolve aliases first
    resolved_query = aliases.get(query, query)

    # Find all titles that contain the query
    matches = [title for title in media if resolved_query in normalize(title)]
    return [media[title] for title in matches if media.get(title)]
def get_all_parts(query):
    query = normalize(query)
    pattern = re.compile(rf"^{re.escape(query)}(\s|:|$)", re.IGNORECASE)

    store = load_json(STORE_PATH)
    media = store.get("media", {})
    aliases = store.get("aliases", {})

    resolved_query = normalize(aliases.get(query, query))
    matches = [title for title in media if pattern.match(normalize(title))]
    return matches  # Return titles, not IDs
# ─── Matching Logic ─────────────────────────────────────────────────────
def normalize(text):
    return re.sub(r'\s+', ' ', re.sub(r'[^\w\s]', '', text.lower())).strip()

def find_best_match(query, threshold=0.85):
    query = normalize(query)
    best, score = None, threshold
    for key in get_all_titles():
        s = difflib.SequenceMatcher(None, query, normalize(key)).ratio()
        if s > score:
            best, score = key, s
    return best

def suggest_matches(query, top_n=3):
    query = normalize(query)
    scores = [(key, difflib.SequenceMatcher(None, query, normalize(key)).ratio()) for key in get_all_titles()]
    scores.sort(key=lambda x: x[1], reverse=True)
    return [k for k, _ in scores[:top_n]]

# ─── Subscription Check ─────────────────────────────────────────────────
def is_user_subscribed(user_id):
    try:
        status = bot.get_chat_member(CHANNEL, user_id).status
        return status in ['member', 'administrator', 'creator']
    except:
        return False

def send_subscription_prompt(message):
    join_url = f"https://t.me/{CHANNEL.lstrip('@')}"
    kb = types.InlineKeyboardMarkup().add(types.InlineKeyboardButton("🔔 Join Channel", url=join_url))
    bot.send_message(message.chat.id, "🚫 You must join our channel to use this bot.", reply_markup=kb)

# ─── Forward Map Persistence ────────────────────────────────────────────
def track_forwarded(admin_msg_id, user_id):
    log = load_json(FORWARD_LOG)
    log[str(admin_msg_id)] = user_id
    save_json(FORWARD_LOG, log)

# ─── Public Commands ────────────────────────────────────────────────────
@bot.message_handler(commands=['start'])
def handle_start(message):
    if is_user_subscribed(message.from_user.id):
        bot.send_message(message.chat.id, f"👋 Hi {message.from_user.first_name}, I’m here to help you find movies or shows.")
        bot.send_message(message.chat.id, "🍿 Try typing one!")
    else:
        send_subscription_prompt(message)

@bot.message_handler(commands=['help'])
def handle_help(message):
    if is_user_subscribed(message.from_user.id):
        help_text = (
            "🤖 How to Use This Bot:\n\n"
            "1. Search for Movies or Shows by typing the name.\n"
            "2. Get Instant Links if available.\n"
            "3. Request New Titles and I’ll forward to admin.\n\n"
            "📢 You must join the channel for latest updates."
        )
        bot.send_message(message.chat.id, help_text)
    else:
        send_subscription_prompt(message)

@bot.message_handler(func=lambda msg: msg.text and normalize(msg.text) in ["hi", "hello", "hey"])
def greet_user(msg):
    if is_user_subscribed(msg.from_user.id):
        bot.send_message(msg.chat.id, f"👋 Hey {msg.from_user.first_name}, Search for a movie or show—if it’s not here yet, it’s on the way! 🍿")
    else:
        send_subscription_prompt(msg)

# ─── Admin Commands ─────────────────────────────────────────────────────
def admin_only(func):
    def wrapper(msg):
        if msg.from_user.id == ADMIN_ID:
            return func(msg)
    return wrapper

@bot.message_handler(commands=['add'])
@admin_only
def cmd_add(msg):
    lines = msg.text.split('\n')[1:]
    added = []
    for line in lines:
        if '|' not in line: continue
        name, mid = line.strip().split('|', maxsplit=1)
        add_title(normalize(name), int(mid.strip()))
        added.append(f"✅ Added '{name.strip()}' with ID {mid.strip()}")
    bot.reply_to(msg, "\n".join(added) if added else "⚠️ No valid entries found. Use: /add name|message_id")

@bot.message_handler(commands=['add_alias'])
@admin_only
def cmd_add_alias(msg):
    try:
        alias, real = msg.text.split(maxsplit=1)[1].split("|")
        add_alias(normalize(alias), normalize(real))
        bot.reply_to(msg, f"✅ Alias '{alias}' → '{real}' added.")
    except:
        bot.reply_to(msg, "Usage: /add_alias alias|title")

@bot.message_handler(commands=['list'])
@admin_only
def cmd_list(msg):
    data = load_json(STORE_PATH).get("media", {})
    chunk = ""
    for k, v in data.items():
        line = f"{k} → {v}\n"
        if len(chunk) + len(line) > 4000:
            bot.send_message(msg.chat.id, chunk)
            chunk = ""
        chunk += line
    if chunk: bot.send_message(msg.chat.id, chunk)