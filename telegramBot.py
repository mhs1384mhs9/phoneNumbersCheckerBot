import telebot
from telebot import types
import os
import re



# ================== Configuration ==================
BOT_TOKEN = "8216085982:AAFvvJO7aPcyaoAf8PZM-k3w2KoFznM2eXY"  # Your Telegram Bot Token
STATUS_FILE = "status.txt"      # File to communicate status with main.py
NUMBERS_FILE = "numbers.txt"    # File where valid numbers are stored
# ===================================================

bot = telebot.TeleBot(BOT_TOKEN)
user_states = {} # A simple dictionary to manage user state (e.g., waiting for a file)

# --- Status Management Functions ---
def set_status(new_status):
    """Writes the current bot status to the status file."""
    try:
        with open(STATUS_FILE, 'w', encoding='utf-8') as f:
            f.write(new_status)
        print(f"Status set to: {new_status}")
        return True
    except Exception as e:
        print(f"Error writing to status file: {e}")
        return False

def get_status():
    """Reads the current bot status from the status file."""
    try:
        if os.path.exists(STATUS_FILE):
            with open(STATUS_FILE, 'r', encoding='utf-8') as f:
                return f.read().strip()
        return "inactive" # Default to inactive if file doesn't exist
    except Exception as e:
        print(f"Error reading status file: {e}")
        return "inactive"

# --- Keyboard and UI Functions ---
def create_main_keyboard():
    """Creates the main reply keyboard with all buttons."""
    keyboard = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    btn_start = types.KeyboardButton("🟢 Start Automation")
    btn_stop = types.KeyboardButton("🔴 Stop Automation")
    btn_add_numbers = types.KeyboardButton("📲 Add Numbers")
    keyboard.add(btn_start, btn_stop)
    keyboard.add(btn_add_numbers)
    return keyboard

# --- File and Number Processing Functions ---
def validate_numbers(text_content):
    """Validates numbers to ensure they match the '+35389' format."""
    lines = text_content.strip().split('\n')
    valid_numbers = []
    invalid_numbers = []
    pattern = r'^\+35389\d{7}$' # Regex for +35389 followed by 7 digits
    
    for line in lines:
        number = line.strip()
        if number:
            if re.match(pattern, number):
                valid_numbers.append(number)
            else:
                invalid_numbers.append(number)
    return valid_numbers, invalid_numbers

def add_numbers_to_file(numbers_to_add):
    """Adds a list of numbers to the main numbers file, avoiding duplicates."""
    if not os.path.exists(NUMBERS_FILE):
        open(NUMBERS_FILE, 'w').close() # Create file if it doesn't exist
        
    with open(NUMBERS_FILE, 'r', encoding='utf-8') as f:
        existing_numbers = {line.strip() for line in f if line.strip()}
    
    new_numbers = [num for num in numbers_to_add if num not in existing_numbers]
    
    if new_numbers:
        with open(NUMBERS_FILE, 'a', encoding='utf-8') as f:
            for number in new_numbers:
                f.write(number + '\n')
    
    return len(new_numbers), len(numbers_to_add) - len(new_numbers)

# --- Telegram Bot Handlers ---
@bot.message_handler(commands=['start'])
def send_welcome(message):
    """Handles the /start command."""
    welcome_text = (
        "Welcome to the Automation Bot Manager!\n\n"
        "Use the buttons below to control the process."
    )
    bot.reply_to(message, welcome_text, reply_markup=create_main_keyboard())

@bot.message_handler(func=lambda message: message.text == "🟢 Start Automation")
def start_bot_handler(message):
    """Handles the 'Start' command."""
    if set_status("active"):
        response = "✅ Automation process has been ACTIVATED."
    else:
        response = "❌ Error: Could not set status to active."
    bot.reply_to(message, response)

@bot.message_handler(func=lambda message: message.text == "🔴 Stop Automation")
def stop_bot_handler(message):
    """Handles the 'Stop' command."""
    if set_status("inactive"):
        response = "⏹️ Automation process has been DEACTIVATED."
    else:
        response = "❌ Error: Could not set status to inactive."
    bot.reply_to(message, response)

@bot.message_handler(func=lambda message: message.text == "📲 Add Numbers")
def add_numbers_handler(message):
    """Handles the 'Add Numbers' button press."""
    current_status = get_status()
    if current_status == "active":
        bot.reply_to(message, "⚠️ **Action not allowed!**\nPlease stop the automation process first before adding new numbers.")
        return
    
    user_states[message.from_user.id] = "awaiting_file"
    bot.reply_to(message, "Please upload a `.txt` file containing the phone numbers (each on a new line).")

@bot.message_handler(content_types=['document'])
def handle_document(message):
    """Handles file uploads from the user."""
    user_id = message.from_user.id
    if user_states.get(user_id) != "awaiting_file":
        return # Ignore files sent without pressing the button first

    # Final safety check: ensure the bot is still inactive
    if get_status() == "active":
        bot.reply_to(message, "❌ **Upload failed!**\nThe automation process was started. Please stop it and try again.")
        user_states.pop(user_id, None)
        return

    if not message.document.file_name.endswith('.txt'):
        bot.reply_to(message, "❌ Invalid file type. Please upload a `.txt` file.")
        return
    
    try:
        bot.send_message(user_id, "Processing file, please wait...")
        file_info = bot.get_file(message.document.file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        file_content = downloaded_file.decode('utf-8')
        
        valid_numbers, invalid_numbers = validate_numbers(file_content)
        
        if not valid_numbers:
            bot.reply_to(message, "No valid numbers found in the file. Numbers must start with `+35389` and be 12 digits long.")
            return

        new_count, duplicate_count = add_numbers_to_file(valid_numbers)
        
        # Create a report
        report = (
            f"✅ **File Processed Successfully!**\n\n"
            f"📊 **Report:**\n"
            f"- `{new_count}` new numbers were added.\n"
            f"- `{duplicate_count}` duplicate numbers were ignored.\n"
            f"- `{len(invalid_numbers)}` invalid numbers were found."
        )
        bot.reply_to(message, report, parse_mode="Markdown")

    except Exception as e:
        bot.reply_to(message, f"An error occurred while processing the file: {e}")
    finally:
        user_states.pop(user_id, None) # Clean up user state

if __name__ == "__main__":
    print("Telegram Bot is starting...")
    # Set initial status to 'inactive' on startup
    if not os.path.exists(STATUS_FILE):
        set_status("inactive")
    print("Bot is waiting for messages...")
    bot.polling(none_stop=True)