import os
import time
import requests

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_USERNAME = os.environ["CHANNEL_USERNAME"]  # مثل @my_channel یا -100xxxxxxxxxx

API = f"https://api.telegram.org/bot{BOT_TOKEN}"
DOWNLOAD_DIR = os.path.join(os.getcwd(), "downloads")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# ذخیره‌ی آخرین offset برای جلوگیری از پردازش تکراری
OFFSET_FILE = "offset.txt"


def load_offset():
    if os.path.exists(OFFSET_FILE):
        with open(OFFSET_FILE) as f:
            return int(f.read().strip() or 0)
    return 0


def save_offset(offset):
    with open(OFFSET_FILE, "w") as f:
        f.write(str(offset))


def get_updates(offset):
    r = requests.get(f"{API}/getUpdates", params={"offset": offset, "timeout": 20}, timeout=30)
    return r.json().get("result", [])


def download_file(url, filename):
    path = os.path.join(DOWNLOAD_DIR, filename)
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(path, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                if chunk:
                    f.write(chunk)
    return path


def upload_to_channel(path, caption=""):
    # sendDocument برای فایل‌های تا ۲GB (نیازمند Local Bot API برای >50MB)
    # اگر فایل ویدیو است و می‌خواهید به‌صورت ویدیو ارسال شود، متد را به sendVideo تغییر دهید
    with open(path, "rb") as f:
        r = requests.post(
            f"{API}/sendDocument",
            data={"chat_id": CHANNEL_USERNAME, "caption": caption},
            files={"document": f},
            timeout=600,
        )
    print("upload status:", r.status_code, r.text[:300])
    return r.ok


def process_link(link, filename):
    print(f"downloading {link} -> {filename}")
    path = download_file(link, filename)
    print("downloaded size:", os.path.getsize(path))
    ok = upload_to_channel(path, caption=link)
    print("upload ok:", ok)
    os.remove(path)


def main():
    offset = load_offset()
    deadline = time.time() + 60 * 10  # ۱۰ دقیقه گوش می‌دهد
    processed_links = set()

    while time.time() < deadline:
        updates = get_updates(offset)
        for upd in updates:
            offset = upd["update_id"] + 1
            save_offset(offset)

            msg = upd.get("message") or upd.get("channel_post") or {}
            text = msg.get("text", "")

            # هر پیامی که لینک باشد را پردازش کن (بدون بررسی فرستنده)
            if "http://" in text or "https://" in text:
                link = text.strip().split()[0]
                if link in processed_links:
                    continue
                processed_links.add(link)

                # نام فایل از لینک
                filename = link.split("/")[-1].split("?")[0] or f"file_{upd['update_id']}"
                if "." not in filename:
                    filename += ".mp4"

                try:
                    process_link(link, filename)
                except Exception as e:
                    print("error:", e)

        time.sleep(2)


if __name__ == "__main__":
    main()
