"""Стежить за friend_code.txt і надсилає нові коди в Telegram. Без залежностей."""

import html
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

SOURCE_URL = (
    "https://raw.githubusercontent.com/BolgarMaxym97/"
    "friend-auto-add-tool-3ds/main/db/friend_code.txt"
)
STATE_FILE = Path(__file__).with_name("seen_codes.txt")
CODES_PER_MESSAGE = 40  # із запасом до ліміту Telegram у 4096 символів


def parse(text):
    """Повертає {код: ім'я}, пропускаючи коментарі та порожні рядки."""
    codes = {}
    for line in text.splitlines():
        line = line.strip().lstrip("\ufeff")
        if not line or line.startswith("#"):
            continue
        code, _, name = line.partition("|")
        codes[code.strip()] = name.strip()
    return codes


def download():
    with urllib.request.urlopen(SOURCE_URL, timeout=30) as response:
        return response.read().decode("utf-8")


def send(text):
    token = os.environ["TELEGRAM_BOT_TOKEN"].strip()
    payload = {
        "chat_id": os.environ["TELEGRAM_CHAT_ID"].strip(),
        "text": text,
        "parse_mode": "HTML",
    }
    # Необов'язково: номер гілки (теми) у групі.
    thread_id = os.environ.get("TELEGRAM_THREAD_ID", "").strip()
    if thread_id:
        payload["message_thread_id"] = int(thread_id)
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30):
            pass
    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", "replace")
        sys.exit(f"Telegram повернув помилку {error.code}: {details}")


def save(seen):
    STATE_FILE.write_text("\n".join(seen) + "\n", encoding="utf-8", newline="\n")


def format_line(code, name):
    line = f"<code>{html.escape(code)}</code>"
    return f"{line} | {html.escape(name)}" if name else line


def main():
    codes = parse(download())
    if not codes:
        sys.exit("У файлі не знайдено жодного коду, стан не змінюю.")

    # Перший запуск: запам'ятати наявні коди, а не розсилати їх усі.
    if not STATE_FILE.exists():
        send(f"✅ Монітор запущено. Кодів у базі: {len(codes)}")
        save(list(codes))
        print(f"Перший запуск, збережено кодів: {len(codes)}")
        return

    seen = STATE_FILE.read_text(encoding="utf-8").split("\n")
    seen = [code for code in seen if code]
    known = set(seen)
    new = [(code, name) for code, name in codes.items() if code not in known]
    print(f"Нових кодів: {len(new)}")

    for start in range(0, len(new), CODES_PER_MESSAGE):
        chunk = new[start : start + CODES_PER_MESSAGE]
        lines = "\n".join(format_line(code, name) for code, name in chunk)
        send(f"🆕 Нові коди друзів:\n\n{lines}")
        # Зберігаємо лише після успішної відправки, щоб нічого не загубити.
        seen += [code for code, _ in chunk]
        save(seen)


if __name__ == "__main__":
    main()
