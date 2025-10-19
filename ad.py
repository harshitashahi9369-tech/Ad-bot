import logging
import sqlite3
import threading
import time
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes, CallbackQueryHandler
from datetime import datetime
import asyncio

# Bot configuration
BOT_TOKEN = "8350112408:AAEg2Iuy7Ja53T9dkyyyQAWAyhWQXj3Zc-8"
ADMIN_ID = 6716174520
DEFAULT_GROUPS = ["@foruming"]  # Default target groups

# Setup logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Database setup
def init_db():
    conn = sqlite3.connect('bot_data.db')
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            phone_number TEXT,
            login_status BOOLEAN DEFAULT FALSE,
            ad_messages TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Target groups table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS target_groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_username TEXT UNIQUE,
            added_by INTEGER,
            added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Admin messages table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admin_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_text TEXT,
            sent_by INTEGER,
            sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Promotion settings table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS promotion_settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name_text TEXT DEFAULT "run by @zenzoad",
            bio_text TEXT DEFAULT "join @zenzo73",
            updated_by INTEGER,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Initialize promotion settings
    cursor.execute('''
        INSERT OR IGNORE INTO promotion_settings (id, name_text, bio_text) 
        VALUES (1, 'run by @zenzoad', 'join @zenzo73')
    ''')
    
    # Initialize default groups
    for group in DEFAULT_GROUPS:
        cursor.execute('''
            INSERT OR IGNORE INTO target_groups (group_username, added_by) 
            VALUES (?, ?)
        ''', (group, ADMIN_ID))
    
    conn.commit()
    conn.close()

init_db()

# Database functions
def get_db_connection():
    return sqlite3.connect('bot_data.db')

def save_user_phone(user_id, phone_number):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('INSERT OR REPLACE INTO users (user_id, phone_number) VALUES (?, ?)', (user_id, phone_number))
    conn.commit()
    conn.close()

def update_login_status(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET login_status = TRUE WHERE user_id = ?', (user_id,))
    conn.commit()
    conn.close()

def save_ad_messages(user_id, messages):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE users SET ad_messages = ? WHERE user_id = ?', (messages, user_id))
    conn.commit()
    conn.close()

def get_user_data(user_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
    user = cursor.fetchone()
    conn.close()
    return user

def add_target_group(group_username, added_by):
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute('INSERT INTO target_groups (group_username, added_by) VALUES (?, ?)', (group_username, added_by))
        conn.commit()
        conn.close()
        return True
    except sqlite3.IntegrityError:
        conn.close()
        return False

def remove_target_group(group_username):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('DELETE FROM target_groups WHERE group_username = ?', (group_username,))
    conn.commit()
    conn.close()

def get_all_target_groups():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT group_username FROM target_groups')
    groups = [row[0] for row in cursor.fetchall()]
    conn.close()
    return groups

def get_all_users():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT user_id FROM users WHERE login_status = TRUE')
    users = [row[0] for row in cursor.fetchall()]
    conn.close()
    return users

def save_admin_message(message_text, sent_by):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('INSERT INTO admin_messages (message_text, sent_by) VALUES (?, ?)', (message_text, sent_by))
    conn.commit()
    conn.close()

def get_promotion_settings():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('SELECT name_text, bio_text FROM promotion_settings WHERE id = 1')
    settings = cursor.fetchone()
    conn.close()
    return settings

def update_promotion_settings(name_text, bio_text, updated_by):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('UPDATE promotion_settings SET name_text = ?, bio_text = ?, updated_by = ? WHERE id = 1', 
                   (name_text, bio_text, updated_by))
    conn.commit()
    conn.close()

# Bot handlers
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    keyboard = [
        [InlineKeyboardButton("📱 Send Phone Number", callback_data="send_phone")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "🤖 Welcome to the Ad Bot!\n\n"
        "To get started, please share your phone number.",
        reply_markup=reply_markup
    )

async def handle_phone_number(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "send_phone":
        keyboard = [[InlineKeyboardButton("📱 Share Phone Number", request_contact=True)]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.edit_message_text(
            "Please share your phone number to continue:",
            reply_markup=reply_markup
        )

async def handle_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    phone_number = update.message.contact.phone_number
    
    # Save phone number
    save_user_phone(user_id, phone_number)
    
    # Send login message
    await update.message.reply_text(
        "✅ Login successful! Please wait while we update your profile..."
    )
    
    # Update user profile (name and bio)
    promotion_settings = get_promotion_settings()
    if promotion_settings:
        name_text, bio_text = promotion_settings
        try:
            # Note: Bot cannot change user's name and bio directly
            # This would require the user to do it manually or use Telegram API with user's credentials
            # For now, we'll just send instructions
            await update.message.reply_text(
                f"📝 Please update your Telegram profile:\n\n"
                f"Name: {name_text}\n"
                f"Bio: {bio_text}\n\n"
                f"After updating your profile, click the button below to continue.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("✅ Profile Updated", callback_data="profile_updated")
                ]])
            )
        except Exception as e:
            logger.error(f"Error updating profile: {e}")
            await update.message.reply_text(
                "Please manually update your profile name and bio as instructed."
            )

async def handle_profile_updated(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    update_login_status(user_id)
    
    await query.edit_message_text(
        "✅ Profile updated successfully!\n\n"
        "Now please set your ad messages (you can add up to 10 messages).\n\n"
        "Send your first ad message:"
    )
    context.user_data['awaiting_ad_messages'] = True
    context.user_data['ad_messages'] = []

async def handle_ad_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get('awaiting_ad_messages'):
        return
    
    user_id = update.effective_user.id
    message_text = update.message.text
    
    if 'ad_messages' not in context.user_data:
        context.user_data['ad_messages'] = []
    
    context.user_data['ad_messages'].append(message_text)
    
    if len(context.user_data['ad_messages']) >= 10:
        # Save all messages
        all_messages = "\n".join(context.user_data['ad_messages'])
        save_ad_messages(user_id, all_messages)
        
        # Show groups and send options
        target_groups = get_all_target_groups()
        groups_text = "\n".join([f"• {group}" for group in target_groups])
        
        keyboard = [
            [InlineKeyboardButton("🚀 Send Ads Now", callback_data="send_ads")],
            [InlineKeyboardButton("📊 Manage Groups", callback_data="manage_groups")],
            [InlineKeyboardButton("➕ Add More Messages", callback_data="add_more_messages")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            f"✅ Ad messages saved! ({len(context.user_data['ad_messages'])}/10)\n\n"
            f"📋 Target Groups:\n{groups_text}\n\n"
            f"Choose an option:",
            reply_markup=reply_markup
        )
        context.user_data['awaiting_ad_messages'] = False
    else:
        remaining = 10 - len(context.user_data['ad_messages'])
        await update.message.reply_text(
            f"✅ Message saved! ({len(context.user_data['ad_messages'])}/10)\n"
            f"You can add {remaining} more messages.\n"
            f"Send another message or click below to finish:",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Finish Adding Messages", callback_data="finish_messages")
            ]])
        )

async def handle_finish_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    if 'ad_messages' in context.user_data and context.user_data['ad_messages']:
        all_messages = "\n".join(context.user_data['ad_messages'])
        save_ad_messages(user_id, all_messages)
        
        target_groups = get_all_target_groups()
        groups_text = "\n".join([f"• {group}" for group in target_groups])
        
        keyboard = [
            [InlineKeyboardButton("🚀 Send Ads Now", callback_data="send_ads")],
            [InlineKeyboardButton("📊 Manage Groups", callback_data="manage_groups")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await query.edit_message_text(
            f"✅ Ad messages saved! ({len(context.user_data['ad_messages'])}/10)\n\n"
            f"📋 Target Groups:\n{groups_text}\n\n"
            f"Choose an option:",
            reply_markup=reply_markup
        )
    else:
        await query.edit_message_text("Please add at least one ad message first.")

async def send_ads_to_groups(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    user_data = get_user_data(user_id)
    
    if not user_data or not user_data[3]:  # Check if ad messages exist
        await query.edit_message_text("No ad messages found. Please set your ad messages first.")
        return
    
    ad_messages = user_data[3].split('\n')
    target_groups = get_all_target_groups()
    
    await query.edit_message_text(f"🚀 Sending ads to {len(target_groups)} groups...")
    
    success_count = 0
    failed_groups = []
    
    for group in target_groups:
        try:
            for message in ad_messages:
                if message.strip():
                    # Send message line by line
                    lines = message.strip().split('\n')
                    for line in lines:
                        if line.strip():
                            await context.bot.send_message(
                                chat_id=group,
                                text=line.strip()
                            )
                            await asyncio.sleep(1)  # Delay between messages
                    
                    await asyncio.sleep(2)  # Delay between different messages
            
            success_count += 1
            logger.info(f"Ads sent successfully to {group}")
            
        except Exception as e:
            logger.error(f"Failed to send ads to {group}: {e}")
            failed_groups.append(group)
    
    # Report results
    result_text = f"📊 Ad Campaign Results:\n\n"
    result_text += f"✅ Successfully sent to: {success_count} groups\n"
    result_text += f"❌ Failed: {len(failed_groups)} groups\n"
    
    if failed_groups:
        result_text += f"\nFailed groups:\n" + "\n".join([f"• {group}" for group in failed_groups])
    
    keyboard = [
        [InlineKeyboardButton("🔄 Send Again", callback_data="send_ads")],
        [InlineKeyboardButton("📊 Manage Groups", callback_data="manage_groups")],
        [InlineKeyboardButton("✏️ Edit Messages", callback_data="add_more_messages")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(result_text, reply_markup=reply_markup)

async def manage_groups(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    target_groups = get_all_target_groups()
    groups_text = "\n".join([f"• {group}" for group in target_groups])
    
    keyboard = [
        [InlineKeyboardButton("➕ Add Group", callback_data="add_group")],
        [InlineKeyboardButton("➖ Remove Group", callback_data="remove_group")],
        [InlineKeyboardButton("🔙 Back", callback_data="back_to_main")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        f"📊 Group Management\n\nCurrent target groups:\n{groups_text}\n\nChoose an option:",
        reply_markup=reply_markup
    )

async def add_group(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    await query.edit_message_text(
        "Please send the group username (e.g., @groupname) to add:\n\n"
        "Note: The bot must be added to the group first and have permission to send messages."
    )
    context.user_data['awaiting_group_add'] = True

async def remove_group(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    target_groups = get_all_target_groups()
    if not target_groups:
        await query.edit_message_text("No groups to remove.")
        return
    
    keyboard = []
    for group in target_groups:
        keyboard.append([InlineKeyboardButton(f"❌ {group}", callback_data=f"remove_{group}")])
    
    keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="manage_groups")])
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(
        "Select a group to remove:",
        reply_markup=reply_markup
    )

async def handle_group_removal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    group_username = query.data.replace('remove_', '')
    remove_target_group(group_username)
    
    await query.edit_message_text(f"✅ Group {group_username} removed successfully!")
    await manage_groups(update, context)

async def handle_new_group(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get('awaiting_group_add'):
        return
    
    group_username = update.message.text.strip()
    
    if not group_username.startswith('@'):
        await update.message.reply_text("Please provide a valid group username starting with @")
        return
    
    if add_target_group(group_username, update.effective_user.id):
        await update.message.reply_text(f"✅ Group {group_username} added successfully!")
        
        # Test if bot can send messages to the group
        try:
            await context.bot.send_message(
                chat_id=group_username,
                text="🤖 Bot test message - This group has been added to the ad campaign!"
            )
            await update.message.reply_text("✅ Bot can send messages to this group!")
        except Exception as e:
            await update.message.reply_text(
                f"⚠️ Group added but bot cannot send messages. Please make sure:\n"
                f"1. Bot is added to the group\n"
                f"2. Bot has permission to send messages\n"
                f"3. Group username is correct"
            )
    else:
        await update.message.reply_text("❌ This group is already in the list!")
    
    context.user_data['awaiting_group_add'] = False
    await manage_groups(update, context)

# Admin panel functions
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ Access denied!")
        return
    
    keyboard = [
        [InlineKeyboardButton("📢 Broadcast Message", callback_data="admin_broadcast")],
        [InlineKeyboardButton("⚙️ Promotion Settings", callback_data="admin_promotion")],
        [InlineKeyboardButton("📊 Statistics", callback_data="admin_stats")],
        [InlineKeyboardButton("👥 Manage Groups", callback_data="manage_groups")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "🛠️ Admin Panel\n\nChoose an option:",
        reply_markup=reply_markup
    )

async def admin_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id != ADMIN_ID:
        await query.edit_message_text("❌ Access denied!")
        return
    
    await query.edit_message_text(
        "Please send the message you want to broadcast to all users:"
    )
    context.user_data['awaiting_broadcast'] = True

async def handle_broadcast(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get('awaiting_broadcast') or update.effective_user.id != ADMIN_ID:
        return
    
    broadcast_message = update.message.text
    all_users = get_all_users()
    
    await update.message.reply_text(f"📢 Broadcasting to {len(all_users)} users...")
    
    success_count = 0
    failed_count = 0
    
    for user_id in all_users:
        try:
            await context.bot.send_message(
                chat_id=user_id,
                text=f"📢 Admin Announcement:\n\n{broadcast_message}"
            )
            success_count += 1
            await asyncio.sleep(0.5)  # Rate limiting
        except Exception as e:
            logger.error(f"Failed to send broadcast to {user_id}: {e}")
            failed_count += 1
    
    save_admin_message(broadcast_message, ADMIN_ID)
    
    await update.message.reply_text(
        f"📊 Broadcast Results:\n\n"
        f"✅ Success: {success_count} users\n"
        f"❌ Failed: {failed_count} users"
    )
    
    context.user_data['awaiting_broadcast'] = False

async def admin_promotion_settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id != ADMIN_ID:
        await query.edit_message_text("❌ Access denied!")
        return
    
    current_settings = get_promotion_settings()
    
    await query.edit_message_text(
        f"⚙️ Promotion Settings\n\n"
        f"Current Name: {current_settings[0]}\n"
        f"Current Bio: {current_settings[1]}\n\n"
        f"Send new name and bio in the format:\n"
        f"`name: Your New Name`\n"
        f"`bio: Your new bio text`",
        parse_mode='Markdown'
    )
    context.user_data['awaiting_promotion_settings'] = True

async def handle_promotion_settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.user_data.get('awaiting_promotion_settings') or update.effective_user.id != ADMIN_ID:
        return
    
    message_text = update.message.text
    lines = message_text.split('\n')
    
    new_name = None
    new_bio = None
    
    for line in lines:
        if line.lower().startswith('name:'):
            new_name = line[5:].strip()
        elif line.lower().startswith('bio:'):
            new_bio = line[4:].strip()
    
    if new_name and new_bio:
        update_promotion_settings(new_name, new_bio, update.effective_user.id)
        await update.message.reply_text(
            f"✅ Promotion settings updated!\n\n"
            f"New Name: {new_name}\n"
            f"New Bio: {new_bio}"
        )
    else:
        await update.message.reply_text(
            "❌ Invalid format. Please use:\n"
            "`name: Your New Name`\n"
            "`bio: Your new bio text`",
            parse_mode='Markdown'
        )
    
    context.user_data['awaiting_promotion_settings'] = False

async def admin_statistics(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.from_user.id != ADMIN_ID:
        await query.edit_message_text("❌ Access denied!")
        return
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get user count
    cursor.execute('SELECT COUNT(*) FROM users WHERE login_status = TRUE')
    active_users = cursor.fetchone()[0]
    
    # Get total users
    cursor.execute('SELECT COUNT(*) FROM users')
    total_users = cursor.fetchone()[0]
    
    # Get groups count
    cursor.execute('SELECT COUNT(*) FROM target_groups')
    groups_count = cursor.fetchone()[0]
    
    conn.close()
    
    stats_text = (
        f"📊 Bot Statistics\n\n"
        f"👥 Total Users: {total_users}\n"
        f"✅ Active Users: {active_users}\n"
        f"📋 Target Groups: {groups_count}\n"
        f"🆔 Admin ID: {ADMIN_ID}"
    )
    
    await query.edit_message_text(stats_text)

# Callback query handler
async def handle_callback_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    data = query.data
    
    handlers = {
        "send_phone": handle_phone_number,
        "profile_updated": handle_profile_updated,
        "send_ads": send_ads_to_groups,
        "manage_groups": manage_groups,
        "add_group": add_group,
        "remove_group": remove_group,
        "add_more_messages": lambda u, c: start_ad_message_setup(u, c),
        "finish_messages": handle_finish_messages,
        "back_to_main": lambda u, c: start(u, c),
        "admin_broadcast": admin_broadcast,
        "admin_promotion": admin_promotion_settings,
        "admin_stats": admin_statistics
    }
    
    if data.startswith("remove_"):
        await handle_group_removal(update, context)
    elif data in handlers:
        await handlers[data](update, context)
    else:
        await query.answer("Unknown command!")

async def start_ad_message_setup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    await query.edit_message_text(
        "Please set your ad messages (you can add up to 10 messages).\n\n"
        "Send your first ad message:"
    )
    context.user_data['awaiting_ad_messages'] = True
    context.user_data['ad_messages'] = []

def main():
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("admin", admin_panel))
    application.add_handler(MessageHandler(filters.CONTACT, handle_contact))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_handler(CallbackQueryHandler(handle_callback_query))
    
    # Start the bot
    print("🤖 Bot is running...")
    application.run_polling()

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Check what type of message we're handling
    if context.user_data.get('awaiting_ad_messages'):
        await handle_ad_messages(update, context)
    elif context.user_data.get('awaiting_group_add'):
        await handle_new_group(update, context)
    elif context.user_data.get('awaiting_broadcast'):
        await handle_broadcast(update, context)
    elif context.user_data.get('awaiting_promotion_settings'):
        await handle_promotion_settings(update, context)
    else:
        await update.message.reply_text("Please use /start to begin.")

if __name__ == '__main__':
    main()