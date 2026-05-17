import commands
import user_interaction
from flask import Flask
import time

app = Flask(__name__)

@app.route('/')
def keep_alive():
    return "Bot is running", 200

print("Bot is running...")

while True:
    try:

        commands.bot.infinity_polling(timeout=60, long_polling_timeout=30, skip_pending=True)
    except Exception as e:
        print(f"Bot crashed: {e}")
        time.sleep(5)
