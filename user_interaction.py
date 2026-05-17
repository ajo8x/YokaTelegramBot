from commands import (
    bot, is_user_subscribed, send_subscription_prompt,
    find_best_match, get_message_id, suggest_matches,
    CHANNEL_ID, ADMIN_ID, track_forwarded, normalize, get_all_parts
)
from manual_suggestions import manual_suggestions
from telebot import types

# ─── Main Message Handler ────────────────────────────────────────────────
@bot.message_handler(func=lambda m: m.text and normalize(m.text) not in ["hi", "hello", "hey"])
def handle_media_request(message):
    user_id = message.from_user.id

    if not is_user_subscribed(user_id):
        return send_subscription_prompt(message)

    query = normalize(message.text)
    key = find_best_match(query)

    if key:
        part_titles = get_all_parts(key)
        if part_titles:
            if len(part_titles) == 1:
                # Only one match — send it directly
                msg_id = get_message_id(part_titles[0])
                if msg_id:
                    bot.copy_message(
                        chat_id=message.chat.id,
                        from_chat_id=CHANNEL_ID,
                        message_id=msg_id
                    )
                else:
                    bot.send_message(message.chat.id, "Sorry, it’s not available yet ✨")
            else:
                # Multiple parts — show selection buttons
                buttons = [
                    types.InlineKeyboardButton(text=title.title(), callback_data=f"select:{title}")
                    for title in part_titles
                ]
                kb = types.InlineKeyboardMarkup(row_width=1)
                kb.add(*buttons)
                bot.send_message(message.chat.id, f"🎬 Which part of *{key.title()}* would you like to watch?", reply_markup=kb)

            # Forward to admin
            if user_id != ADMIN_ID:
                try:
                    fwd = bot.forward_message(
                        chat_id=ADMIN_ID,
                        from_chat_id=message.chat.id,
                        message_id=message.message_id
                    )
                    track_forwarded(fwd.message_id, user_id)
                except Exception as e:
                    bot.send_message(ADMIN_ID, f"❌ Forward failed: {e}")
            return

    # Override with manual suggestions if available
    suggestions = manual_suggestions.get(query, suggest_matches(query))

    if suggestions:
        buttons = [
            types.InlineKeyboardButton(text=s.title(), callback_data=f"suggest:{s}")
            for s in suggestions
        ]
        kb = types.InlineKeyboardMarkup(row_width=1)
        kb.add(*buttons)
        bot.send_message(message.chat.id, "🤔 Not found. Did you mean one of these?", reply_markup=kb)

    # Forward unknown query to admin
    if user_id != ADMIN_ID:
        try:
            fwd = bot.forward_message(
                chat_id=ADMIN_ID,
                from_chat_id=message.chat.id,
                message_id=message.message_id
            )
            track_forwarded(fwd.message_id, user_id)
        except Exception as e:
            bot.send_message(ADMIN_ID, f"❌ Forward failed: {e}")

# ─── Part Selection Handler ──────────────────────────────────────────────
@bot.callback_query_handler(func=lambda call: call.data.startswith("select:"))
def handle_part_selection(call):
    title = call.data.split("select:", 1)[1]
    msg_id = get_message_id(title)

    bot.answer_callback_query(call.id, text=f"Loading {title.title()}...")

    if msg_id:
        bot.copy_message(
            chat_id=call.message.chat.id,
            from_chat_id=CHANNEL_ID,
            message_id=msg_id
        )
    else:
        bot.send_message(call.message.chat.id, "Sorry, that part isn’t available yet ✨")

# ─── Suggestion Handler ─────────────────────────────────────────────────
@bot.callback_query_handler(func=lambda call: call.data.startswith("suggest:"))
def handle_suggestion(call):
    query = call.data.split("suggest:", 1)[1]
    msg_id = get_message_id(query)

    bot.answer_callback_query(call.id, text=f"Searching for '{query.title()}'...")

    if msg_id:
        bot.copy_message(
            chat_id=call.message.chat.id,
            from_chat_id=CHANNEL_ID,
            message_id=msg_id
        )
    else:
        bot.send_message(call.message.chat.id, "Sorry, it’s not available yet ✨")