# androinAutomation_full_retry_v2.py
import os
import time
import shutil
import subprocess
import datetime
from PIL import Image
import pytesseract
from appium import webdriver
from appium.options.android import UiAutomator2Options

import pytesseract

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# ================== Config ==================
TARGET_KEYWORD = "eightnine"
GOOD_NUMBERS_FILE = "goods.txt"
BAD_NUMBERS_FILE = "bads.txt"
SCREENSHOTS_DIR = "screenshots"
ADB_DEVICE = "emulator-5554"  # or your real device id
START_TAP = (640, 2369)
END_TAP = (640, 1942)
OK_TAP = (640, 1530)
# ============================================

def ensure_dir(dir_path):
    if not os.path.exists(dir_path):
        os.makedirs(dir_path)

def timestamp_str():
    return datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

def read_first_number():
    if not os.path.exists("numbers.txt"):
        print("[ERROR] numbers.txt not found.")
        return None
    with open("numbers.txt", "r", encoding="utf-8") as f:
        line = f.readline().strip()
    return line if line else None

def remove_first_number_safely():
    source_path = "numbers.txt"
    temp_path = "numbers.txt.tmp"
    if not os.path.exists(source_path):
        return
    try:
        with open(source_path, "r", encoding="utf-8") as fin, open(temp_path, "w", encoding="utf-8") as fout:
            next(fin)
            for line in fin:
                fout.write(line)
        shutil.move(temp_path, source_path)
    except StopIteration:
        open(temp_path, "w", encoding="utf-8").close()
        shutil.move(temp_path, source_path)
    except Exception as e:
        print(f"[ERROR] Could not remove first number: {e}")
        if os.path.exists(temp_path):
            os.remove(temp_path)

import os

def save_result(phone_number, status):
    # مطمئن شدن از مسیر درست فایل در پوشه اصلی
    base_dir = os.path.dirname(os.path.abspath(__file__))
    filename = os.path.join(base_dir, GOOD_NUMBERS_FILE if status == "good" else BAD_NUMBERS_FILE)
    
    try:
        # با حالت "a" فایل را باز می‌کنیم؛ اگر نبود ساخته می‌شود
        with open(filename, "a", encoding="utf-8") as f:
            f.write(f"{phone_number}\n")
        print(f"[INFO] Number {phone_number} saved to {filename}")
    except Exception as e:
        print(f"[ERROR] Could not save number {phone_number} to {filename}: {e}")


def finalize_number(phone_number, status):
    save_result(phone_number, status)
    remove_first_number_safely()

def take_screenshot(driver, phone_number):
    ensure_dir(SCREENSHOTS_DIR)
    path = os.path.join(SCREENSHOTS_DIR, f"screenshot_{phone_number}_{timestamp_str()}.png")
    try:
        driver.save_screenshot(path)
        print(f"[INFO] Screenshot saved via Appium: {path}")
    except Exception:
        print("[WARN] Appium screenshot failed, using adb fallback...")
        cmd = f'adb -s {ADB_DEVICE} exec-out screencap -p > "{path}"'
        subprocess.run(cmd, shell=True)
        print(f"[INFO] Screenshot saved via adb: {path}")
    return path

def ocr_check_eight_nine(image_path):
    if not os.path.exists(image_path):
        print(f"[ERROR] Image not found: {image_path}")
        return False
    with Image.open(image_path) as img:
        width, height = img.size
        img = img.crop((0, 0, width, height // 2))
        text = pytesseract.image_to_string(img)
    cleaned = text.lower().replace(" ", "").replace(",", "").replace(".", "")
    print(f"[OCR CLEANED TEXT]:\n{cleaned}")
    if TARGET_KEYWORD in cleaned:
        print("[INFO] Found 'eightnine' → GOOD")
        return True
    else:
        print("[INFO] 'eightnine' NOT found → BAD")
        return False

def tap_coords(driver, coords):
    try:
        driver.tap([coords])
        return True
    except Exception:
        try:
            driver.execute_script("mobile: tap", {"x": coords[0], "y": coords[1]})
            return True
        except Exception as e:
            print(f"[ERROR] tap failed: {e}")
            return False

def try_click_ok(driver, tries=4, delay_between=0.6):
    for _ in range(tries):
        try:
            els = driver.find_elements("xpath",
                "//*[contains(translate(@text,'ok','OK'),'OK') or contains(translate(@content-desc,'ok','OK'),'OK')]")
            if els:
                els[0].click()
                print("[INFO] Clicked OK")
                return True
            tap_coords(driver, OK_TAP)
        except Exception:
            pass
        time.sleep(delay_between)
    return False

def end_call_sequence(driver):
    tap_coords(driver, END_TAP)
    time.sleep(0.5)
    try_click_ok(driver)

def get_number_input(driver):
    try:
        el = driver.find_element("class name", "android.widget.EditText")
        return el
    except Exception as e:
        print(f"[WARN] Number input not found: {e}")
        return None

def wait_for_call_and_analyze(driver, phone_number, total_timeout=30):
    start_time = time.time()
    connected = False
    while True:
        try:
            page_source = driver.page_source.lower()
        except Exception:
            page_source = ""

        if "ringing" not in page_source and not connected:
            connected = True
            print(f"[INFO] Call connected! Waiting 10 seconds...")
            time.sleep(10)

            screenshot_path = take_screenshot(driver, phone_number)
            end_call_sequence(driver)

            is_good = ocr_check_eight_nine(screenshot_path)
            finalize_number(phone_number, "good" if is_good else "bad")
            return "analysis_done"

        if any(k in page_source for k in ('busy', 'failed', 'ended', 'call ended')):
            print(f"[INFO] Call failed/busy/ended early.")
            end_call_sequence(driver)
            finalize_number(phone_number, 'bad')
            return "failed"

        if time.time() - start_time > total_timeout:
            print("[INFO] Call did not connect within timeout.")
            finalize_number(phone_number, 'bad')
            return "timeout"

        time.sleep(0.5)

def main():
    options = UiAutomator2Options()
    options.platform_name = "Android"
    options.device_name = ADB_DEVICE
    options.udid = ADB_DEVICE
    options.automation_name = "UiAutomator2"
    options.app_package = "io.efon"
    options.app_activity = ".MainActivity"
    options.no_reset = True

    driver = None
    while True:
        phone_number = read_first_number()
        if not phone_number:
            print("[INFO] All numbers processed or numbers.txt empty. Sleeping 8s...")
            time.sleep(8)
            continue

        while True:
            try:
                if driver is None:
                    print("[INFO] Connecting to Appium server...")
                    driver = webdriver.Remote("http://localhost:4723", options=options)
                    time.sleep(4)
                    print("[INFO] Appium connected. App is running.")

                input_field = get_number_input(driver)
                if input_field is None:
                    print(f"[WARN] Could not find input field for {phone_number}. Trying to end call and click OK before retrying...")
                    # اینجا اضافه شد
                    end_call_sequence(driver)  # لمس END_TAP و تلاش برای OK
                    time.sleep(1)              # کمی مکث قبل از retry
                    continue

                input_field.clear()
                input_field.send_keys(phone_number)
                tap_coords(driver, START_TAP)
                print(f"[INFO] Started call for number: {phone_number}")

                result = wait_for_call_and_analyze(driver, phone_number, total_timeout=30)
                print(f"[INFO] Processing result for {phone_number}: {result}")
                break  # exit retry for this number

            except Exception as e:
                print(f"[ERROR] Exception while processing {phone_number}: {e}")
                print("[INFO] Restarting Appium session...")
                try:
                    driver.quit()
                except:
                    pass
                driver = None
                time.sleep(2)


if __name__ == "__main__":
    ensure_dir(SCREENSHOTS_DIR)
    main()
