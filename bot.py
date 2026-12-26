import os
import time
import requests

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_USERNAME = os.environ["CHANNEL_USERNAME"]

API = f"https://api.telegram.org/bot{BOT_TOKEN}"
DOWNLOAD_DIR = os.path.join(os.getcwd(), "downloads")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)


def get_updates(offset=None):
    params = {"timeout": 20}
    if offset is not None:
        params["offset"] = offset
    r = requests.get(f"{API}/getUpdates", params=params, timeout=30)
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


def process_link(link, filename, update_id):
    print(f"downloading {link} -> {filename}")
    path = download_file(link, filename)
    print("downloaded size:", os.path.getsize(path))
    ok = upload_to_channel(path, caption=link)
    print("upload ok:", ok)
    os.remove(path)


def main():
    # در هر Run، پیام‌های موجود را یک بار می‌خوانیم و پردازش می‌کنیم
    updates = get_updates()
    print("updates count:", len(updates))

    processed_links = set()

    for upd in updates:
        msg = upd.get("message") or upd.get("channel_post") or {}
        text = msg.get("text", "")

        if "http://" in text or "https://" in text:
            link = text.strip().split()[0]
            if link in processed_links:
                continue
            processed_links.add(link)

            filename = link.split("/")[-1].split("?")[0] or f"file_{upd['update_id']}"
            if "." not in filename:
                filename += ".mp4"

            try:
                process_link(link, filename, upd["update_id"])
            except Exception as e:
                print("error:", e)

    # چند ثانیه صبر می‌کنیم تا اگر پیام جدیدی در حین اجرا آمد، در دور بعدی خوانده شود
    time.sleep(5)
    updates2 = get_updates()
    for upd in updates2:
        if upd["update_id"] in {u["update_id"] for u in updates}:
            continue
        msg = upd.get("message") or upd.get("channel_post") or {}
        text = msg.get("text", "")
        if "http://" in text or "https://" in text:
            link = text.strip().split()[0]
            if link in processed_links:
                continue
            processed_links.add(link)
            filename = link.split("/")[-1].split("?")[0] or f"file_{upd['update_id']}"
            if "." not in filename:
                filename += ".mp4"
            try:
                process_link(link, filename, upd["update_id"])
            except Exception as e:
                print("error:", e)


if __name__ == "__main__":
    main()
