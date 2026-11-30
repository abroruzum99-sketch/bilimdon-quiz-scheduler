import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = os.getenv("CHANNEL_ID", "@Bilimdon_Quiz_UZ")
BANK = Path("questions.json")
STATE = Path("used_questions.json")


def api(method, payload):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
    data = urllib.parse.urlencode(payload).encode()
    req = urllib.request.Request(url, data=data)
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            result = json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        # Telegram's response body explains the cause; never print the tokenized URL.
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Telegram API {method} returned HTTP {exc.code}: {detail}") from None
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API {method} failed: {result}")
    return result["result"]


def main():
    bank = json.loads(BANK.read_text(encoding="utf-8"))
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"used": []}
    used = set(state.get("used", []))
    available = [q for q in bank if q["id"] not in used]
    if len(available) < 10:
        print(f"Only {len(available)} unused questions remain; add more to questions.json before next run.")
        sys.exit(2)
    now = datetime.now(timezone.utc)
    slot = "lunch" if now.hour < 12 else "evening"
    rng = __import__("random").Random(now.strftime("%Y-%m-%d") + slot)
    rng.shuffle(available)
    batch = available[:10]
    for q in batch:
        api("sendPoll", {
            "chat_id": CHANNEL_ID,
            "question": f'{q["category"]} | {q["question"]}',
            "options": json.dumps(q["options"], ensure_ascii=False),
            "type": "quiz",
            "correct_option_id": str(q["answer"]),
            "is_anonymous": "true",
            "allows_multiple_answers": "false"
        })
        used.add(q["id"])
        STATE.write_text(json.dumps({"used": sorted(used)}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f'Sent {q["id"]}: {q["question"]}')


if __name__ == "__main__":
    main()
