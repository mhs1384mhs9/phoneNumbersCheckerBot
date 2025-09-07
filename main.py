import subprocess
import time
import os
import threading
import sys
from datetime import datetime
import telebot

# ================== Configuration ==================
# --- These must match your telegramBot.py settings ---
BOT_TOKEN = "8216085982:AAFvvJO7aPcyaoAf8PZM-k3w2KoFznM2eXY"
CHANNEL_ID = -1003017119421
# --- Script and File Names ---
ANDROID_SCRIPT = "androinAtumation.py"
STATUS_FILE = "status.txt"
GOODS_FILE = "goods.txt"
# ===================================================

# Initialize a bot instance for sending notifications
try:
    sender_bot = telebot.TeleBot(BOT_TOKEN)
except Exception as e:
    print(f"[{datetime.now()}] ERROR: Could not initialize Telegram Bot. Is the token correct? Error: {e}")
    sender_bot = None

def log(message):
    """Prints a message with a timestamp."""
    print(f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}")

def notify_channel(message):
    """Sends a notification to the specified Telegram channel."""
    if not sender_bot:
        log(f"Telegram notification failed: Bot not initialized. Message: {message}")
        return
    try:
        sender_bot.send_message(CHANNEL_ID, message, parse_mode="Markdown")
        log(f"Successfully sent to Telegram: {message}")
    except Exception as e:
        log(f"ERROR: Could not send message to Telegram channel. Error: {e}")

def watch_goods_file(process, sent_numbers_set):
    """Monitors goods.txt for new entries and sends them to Telegram."""
    log("File watcher started for goods.txt...")
    while process.poll() is None:  # Run as long as the android process is alive
        try:
            if os.path.exists(GOODS_FILE):
                with open(GOODS_FILE, 'r', encoding='utf-8') as f:
                    current_numbers = {line.strip() for line in f if line.strip()}
                
                newly_added = current_numbers - sent_numbers_set
                
                if newly_added:
                    for number in newly_added:
                        log(f"New number found in {GOODS_FILE}: {number}")
                        # Ensure only the new number is sent to the channel
                        
                        #notify_channel(f"✅ **New Good Number Found:** `{number}`")
                        notify_channel(f"`{number}`")
                        sent_numbers_set.add(number)
            
        except Exception as e:
            log(f"ERROR in file watcher: {e}")
        
        time.sleep(5)
    log("Android process stopped. File watcher is exiting.")

def main():
    """The main orchestrator function."""
    android_process = None
    sent_numbers = set()

    if os.path.exists(GOODS_FILE):
        with open(GOODS_FILE, 'r', encoding='utf-8') as f:
            sent_numbers = {line.strip() for line in f if line.strip()}
        log(f"Loaded {len(sent_numbers)} existing numbers from {GOODS_FILE}.")

    log("Main controller started. Waiting for commands from Telegram...")

    while True:
        try:
            if os.path.exists(STATUS_FILE):
                with open(STATUS_FILE, 'r', encoding='utf-8') as f:
                    status = f.read().strip()
            else:
                status = "inactive"

            is_running = android_process is not None and android_process.poll() is None

            if status == "active" and not is_running:
                log("Status is 'active'. Attempting to start androidAutomation.py...")
                
                try:
                    python_executable = sys.executable
                    
                    android_process = subprocess.Popen(
                        [python_executable, ANDROID_SCRIPT],
                        creationflags=subprocess.CREATE_NEW_CONSOLE  # این خط یک پنجره جدید ایجاد می‌کند
                    )
                    log(f"Android automation process started successfully with PID: {android_process.pid}")
                    
                    watcher_thread = threading.Thread(target=watch_goods_file, args=(android_process, sent_numbers))
                    watcher_thread.daemon = True
                    watcher_thread.start()

                except FileNotFoundError:
                    log(f"FATAL ERROR: Could not find the script '{ANDROID_SCRIPT}'.")
                    with open(STATUS_FILE, 'w') as f: f.write("inactive")
                    
                except Exception as e:
                    log(f"FATAL ERROR: An unexpected error occurred while starting the process: {e}")
                    with open(STATUS_FILE, 'w') as f: f.write("inactive")

            elif status == "inactive" and is_running:
                log("Status is 'inactive'. Stopping androidAutomation.py...")
                android_process.terminate()
                android_process.wait()
                android_process = None
                log("Android automation process stopped.")
                
        except Exception as e:
            log(f"CRITICAL: An error occurred in the main loop: {e}")
            if android_process:
                android_process.terminate()
                android_process = None

        time.sleep(5)

if __name__ == "__main__":
    main()