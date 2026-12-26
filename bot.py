import os
import time
import requests

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_USERNAME = os.environ["CHANNEL_USERNAME"]

API = f"https://api.telegram.org/bot{BOT_TOKEN}"
DOWNLOAD_DIR = os.path.join(os.getcwd(), "downloads")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)


def get_updates(offset=None, timeout=30):
    params = {"timeout": timeout}
    if offset is not None:
        params["offset"] = offset
    r = requests.get(f"{API}/getUpdates", params=params, timeout=timeout + 20)
    return r.json().get("result", [])


def get_last_update_id():
    """آخرین update_id موجود در صف تلگرام را برمی‌گرداند (برای رد کردن پیام‌های قدیمی)."""
    updates = get_updates(offset=None, timeout=0)
    if not updates:
        return None
    return updates[-1]["update_id"]


def send_message(chat_id, text, reply_to=None):
    data = {"chat_id": chat_id, "text": text}
    if reply_to:
        data["reply_to_message_id"] = reply_to
        data["allow_sending_without_reply"] = True
    requests.post(f"{API}/sendMessage", data=data, timeout=30)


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
    data = {"chat_id": CHANNEL_USERNAME, "caption": caption}
    with open(path, "rb") as f:
        r = requests.post(
            f"{API}/sendDocument",
            data=data,
            files={"document": f},
            timeout=600,
        )
    print("upload status:", r.status_code)
    if not r.ok:
        print("upload error:", r.text[:500])
    return r.ok


def process_link(link, filename, chat_id, message_id):
    print(f"downloading {link} -> {filename}")
    path = download_file(link, filename)
    print("downloaded size:", os.path.getsize(path))
    ok = upload_to_channel(path, caption=link)
    print("upload ok:", ok)
    os.remove(path)

    if ok:
        send_message(chat_id, "✅ فایل با موفقیت در کانال آپلود شد.", reply_to=message_id)
    else:
        send_message(chat_id, "❌ آپلود به کانال ناموفق بود.", reply_to=message_id)


def main():
    # مرحله ۱: پیام‌های قدیمی صف را رد کن
    last_id = get_last_update_id()
    if last_id is not None:
        offset = last_id + 1
        # یک بار getUpdates با این offset بزنیم تا تلگرام آن‌ها را تأیید کند
        get_updates(offset=offset, timeout=0)
        print(f"skipped old messages, starting from offset={offset}")
    else:
        offset = None
        print("no old messages, waiting for new ones")

    processed_in_run = set()

    while True:
        updates = get_updates(offset=offset, timeout=30)

        for upd in updates:
            offset = upd["update_id"] + 1

            msg = upd.get("message") or upd.get("channel_post") or {}
            text = msg.get("text", "")
            chat_id = msg.get("chat", {}).get("id")
            message_id = msg.get("message_id")

            if text.strip().startswith("/stop"):
                print("received /stop, exiting.")
                if chat_id:
                    send_message(chat_id, "🛑 ربات متوقف شد.", reply_to=message_id)
                return

            if "http://" in text or "https://" in text:
                link = text.strip().split()[0]

                if link in processed_in_run:
                    print("duplicate in this run, skipping:", link)
                    if chat_id:
                        send_message(chat_id, "⚠️ این لینک در همین اجرا قبلاً پردازش شده است.", reply_to=message_id)
                    continue

                processed_in_run.add(link)

                filename = link.split("/")[-1].split("?")[0] or f"file_{upd['update_id']}"
                if "." not in filename:
                    filename += ".mp4"

                try:
                    process_link(link, filename, chat_id, message_id)
                except Exception as e:
                    print("error:", e)
                    if chat_id:
                        send_message(chat_id, f"❌ خطا: {e}", reply_to=message_id)

        if not updates:
            time.sleep(2)


if __name__ == "__main__":
    main()
