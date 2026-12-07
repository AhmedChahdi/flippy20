import os, requests

def send(text, image=None, dry=False):
    if dry:
        print("\n--- ALERT ---\n" + text + "\n")
        return
    tok, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not tok or not chat:
        print("[telegram] missing token/chat id; printing instead\n" + text)
        return
    base = f"https://api.telegram.org/bot{tok}"
    if image:
        r = requests.post(f"{base}/sendPhoto", data={"chat_id": chat, "photo": image,
                          "caption": text[:1024], "parse_mode": "HTML"}, timeout=20)
        if r.ok:
            return
    requests.post(f"{base}/sendMessage", data={"chat_id": chat, "text": text,
                  "parse_mode": "HTML", "disable_web_page_preview": False}, timeout=20)
