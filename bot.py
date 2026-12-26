import os
import time
import requests

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_USERNAME = os.environ["CHANNEL_USERNAME"]

API = f"https://api.telegram.org/bot{BOT_TOKEN}"
DOWNLOAD_DIR = os.path.join(os.getcwd(), "downloads")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

OFFSET_FILE = "offset.txt"


def load_offset():
    if os.path.exists(OFFSET_FILE):
        try:
            return int(open(OFFSET_FILE).read().strip() or 0)
        except ValueError:
            return 0
    return 0


def save_offset(offset):
    with open(OFFSET_FILE, "w") as f:
        f.write(str(offset))


def get_updates(offset, timeout=30):
    params = {"offset": offset, "timeout": timeout}
    r = requests.get(f"{API}/getUpdates", params=params, timeout=timeout + 20)
    return r.json().get("result", [])


def send_message(chat_id, text):
    requests.post(f"{API}/sendMessage", data={"chat_id": chat_id, "text": text}, timeout=30)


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
    with open(path, "rb") as f:
        r = requests.post(
            f"{API}/sendDocument",
            data={"chat_id": CHANNEL_USERNAME, "caption": caption},
            files={"document": f},
            timeout=600,
        )
    print("upload status:", r.status_code)
    if not r.ok:
        print("upload error:", r.text[:500])
    return r.ok


def process_link(link, filename, chat_id):
    print(f"downloading {link} -> {filename}")
    path = download_file(link, filename)
    print("downloaded size:", os.path.getsize(path))
    ok = upload_to_channel(path, caption=link)
    print("upload ok:", ok)
    os.remove(path)
    if ok:
        send_message(chat_id, "✅ فایل با موفقیت در کانال آپلود شد.")
    else:
        send_message(chat_id, "❌ آپلود به کانال ناموفق بود.")


def main():
    offset = load_offset()
    processed_links = set()
    print(f"starting bot, offset={offset}")

    while True:
        updates = get_updates(offset, timeout=30)

        for upd in updates:
            offset = upd["update_id"] + 1
            save_offset(offset)

            msg = upd.get("message") or upd.get("channel_post") or {}
            text = msg.get("text", "")
            chat_id = msg.get("chat", {}).get("id")

            # دستور /stop
            if text.strip().startswith("/stop"):
                print("received /stop, exiting.")
                if chat_id:
                    send_message(chat_id, "🛑 ربات متوقف شد.")
                return

            if "http://" in text or "https://" in text:
                link = text.strip().split()[0]
                if link in processed_links:
                    continue
                processed_links.add(link)

                filename = link.split("/")[-1].split("?")[0] or f"file_{upd['update_id']}"
                if "." not in filename:
                    filename += ".mp4"

                try:
                    process_link(link, filename, chat_id)
                except Exception as e:
                    print("error:", e)
                    if chat_id:
                        send_message(chat_id, f"❌ خطا: {e}")

        # اگر updates خالی بود، کمی صبر کن تا حلقه بی‌نهایت CPU نسوزاند
        if not updates:
            time.sleep(2)


if __name__ == "__main__":
    main()
