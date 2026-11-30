import json
import os
import random
import sqlite3
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = os.getenv("CHANNEL_ID", "@Bilimdon_Quiz_UZ")
DB_PATH = os.getenv("DATABASE_PATH", "/data/bilimdon_scores.sqlite3")
BANK_PATH = Path(os.getenv("QUESTION_BANK", "questions.json"))
TZ = ZoneInfo("Asia/Tashkent")
QUIZ_SIZE = 15
POLL_OPEN_SECONDS = 86400

def api(method, payload=None, timeout=40):
    url = f"https://api.telegram.org/bot{TOKEN}/{method}"
    data = urllib.parse.urlencode({
        k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else str(v)
        for k, v in (payload or {}).items()
    }).encode()
    req = urllib.request.Request(url, data=data)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            result = json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Telegram {method}: HTTP {exc.code}: {detail[:500]}") from None
    if not result.get("ok"):
        raise RuntimeError(f"Telegram {method}: {result.get('description', result)}")
    return result["result"]

def db():
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript("""
    CREATE TABLE IF NOT EXISTS users(
      user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT,
      last_name TEXT, joined_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS sessions(
      id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
      created_at TEXT NOT NULL, day TEXT NOT NULL, week TEXT NOT NULL,
      question_count INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS polls(
      poll_id TEXT PRIMARY KEY, session_id INTEGER NOT NULL,
      user_id INTEGER NOT NULL, question_id TEXT NOT NULL,
      correct_option INTEGER NOT NULL, answered INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS answers(
      poll_id TEXT PRIMARY KEY, session_id INTEGER NOT NULL,
      user_id INTEGER NOT NULL, question_id TEXT NOT NULL,
      answer_option INTEGER NOT NULL, is_correct INTEGER NOT NULL,
      day TEXT NOT NULL, week TEXT NOT NULL, created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS published(
      period TEXT PRIMARY KEY, published_at TEXT NOT NULL
    );
    """)
    return con

def now_local():
    return datetime.now(TZ)

def period_keys(dt=None):
    dt = dt or now_local()
    day = dt.date().isoformat()
    monday = (dt.date() - timedelta(days=dt.weekday())).isoformat()
    return day, monday

def display_name(user):
    return (user.get("first_name") or "").strip() or (
        "@" + user["username"] if user.get("username") else f"Ishtirokchi {user['id']}"
    )

def remember_user(con, user):
    con.execute("""
      INSERT INTO users(user_id, username, first_name, last_name, joined_at)
      VALUES(?,?,?,?,?)
      ON CONFLICT(user_id) DO UPDATE SET
        username=excluded.username, first_name=excluded.first_name,
        last_name=excluded.last_name
    """, (user["id"], user.get("username"), user.get("first_name"),
          user.get("last_name"), now_local().isoformat()))
    con.commit()

def send_text(chat_id, text):
    return api("sendMessage", {"chat_id": chat_id, "text": text})

def leaderboard(con, period):
    if period == "daily":
        key = now_local().date().isoformat()
        title = "🏆 KUNLIK TOP-10"
        where = "day=?"
    else:
        key = (now_local().date() - timedelta(days=now_local().weekday())).isoformat()
        title = "🏆 HAFTALIK TOP-10"
        where = "week=?"
    rows = con.execute(f"""
      SELECT a.user_id, SUM(a.is_correct) AS points, COUNT(*) AS answered,
             u.username, u.first_name
      FROM answers a LEFT JOIN users u ON u.user_id=a.user_id
      WHERE {where}
      GROUP BY a.user_id
      ORDER BY points DESC, answered DESC, a.user_id ASC
      LIMIT 10
    """, (key,)).fetchall()
    if not rows:
        return title + "\nHozircha natijalar yo‘q. /quiz orqali qatnashing!"
    lines = [title, ""]
    medals = ["🥇", "🥈", "🥉"]
    for i, row in enumerate(rows, 1):
        name = ("@" + row["username"]) if row["username"] else (row["first_name"] or f"Ishtirokchi {row['user_id']}")
        marker = medals[i-1] if i <= 3 else f"{i}."
        lines.append(f"{marker} {name} — {row['points']} ball ({row['answered']} javob)")
    return "\n".join(lines)

def load_bank():
    bank = json.loads(BANK_PATH.read_text(encoding="utf-8"))
    valid = [q for q in bank if isinstance(q.get("options"), list)
             and len(q["options"]) == 4 and isinstance(q.get("answer"), int)]
    if len(valid) < QUIZ_SIZE:
        raise RuntimeError("Savollar bazasida 15 ta yaroqli savol topilmadi.")
    return valid

def select_questions(con, user_id):
    bank = load_bank()
    recent = {r["question_id"] for r in con.execute("""
      SELECT question_id FROM answers
      WHERE user_id=? AND created_at >= ?
    """, (user_id, (now_local() - timedelta(days=7)).isoformat())).fetchall()}
    fresh = [q for q in bank if q["id"] not in recent]
    if len(fresh) < QUIZ_SIZE:
        fresh = bank[:]
    logic = [q for q in fresh if q.get("category") == "Mantiqiy savollar"]
    others = [q for q in fresh if q.get("category") != "Mantiqiy savollar"]
    random.shuffle(logic)
    random.shuffle(others)
    picked = logic[:max(2, min(3, len(logic)))]
    picked += others[:QUIZ_SIZE-len(picked)]
    if len(picked) < QUIZ_SIZE:
        remaining = [q for q in fresh if q not in picked]
        random.shuffle(remaining)
        picked += remaining[:QUIZ_SIZE-len(picked)]
    random.shuffle(picked)
    return picked[:QUIZ_SIZE]

def start_quiz(con, user):
    user_id = user["id"]
    active = con.execute("""
      SELECT s.id, COUNT(p.poll_id) AS total,
             SUM(p.answered) AS answered
      FROM sessions s JOIN polls p ON p.session_id=s.id
      WHERE s.user_id=? AND s.created_at >= ?
      GROUP BY s.id ORDER BY s.id DESC LIMIT 1
    """, (user_id, (now_local()-timedelta(hours=24)).isoformat())).fetchone()
    if active and (active["answered"] or 0) < (active["total"] or 0):
        send_text(user_id, "Sizda yakunlanmagan viktorina bor. Avval undagi savollarga javob bering.")
        return
    questions = select_questions(con, user_id)
    day, week = period_keys()
    cur = con.execute("""
      INSERT INTO sessions(user_id, created_at, day, week, question_count)
      VALUES(?,?,?,?,?)
    """, (user_id, now_local().isoformat(), day, week, len(questions)))
    session_id = cur.lastrowid
    con.commit()
    send_text(user_id, "🧠 BILIMDON QUIZ UZ\n\n15 ta savol. Har bir to‘g‘ri javob — 1 ball. Javoblar reytingga qo‘shiladi. Omad!")
    for i, q in enumerate(questions, 1):
        category = q.get("category", "Umumiy bilimlar").upper()
        payload = {
            "chat_id": user_id,
            "question": f"{i}/15 · {category}\n{q['question']}",
            "options": [{"text": str(x)[:100]} for x in q["options"]],
            "type": "quiz",
            "correct_option_ids": [q["answer"]],
            "is_anonymous": False,
            "allows_revoting": False,
            "open_period": POLL_OPEN_SECONDS,
            "explanation": str(q.get("explanation", "To‘g‘ri javob!"))[:200]
        }
        if q.get("image_url"):
            payload["media"] = {"type": "photo", "media": q["image_url"]}
        sent = api("sendPoll", payload)
        poll_id = sent["poll"]["id"]
        con.execute("""
          INSERT INTO polls(poll_id, session_id, user_id, question_id, correct_option)
          VALUES(?,?,?,?,?)
        """, (poll_id, session_id, user_id, q["id"], q["answer"]))
        con.commit()

def handle_poll_answer(con, answer):
    user = answer.get("user")
    if not user:
        return
    poll_id = answer.get("poll_id")
    options = answer.get("option_ids") or []
    if not options:
        return
    row = con.execute("SELECT * FROM polls WHERE poll_id=?", (poll_id,)).fetchone()
    if not row or row["user_id"] != user["id"] or row["answered"]:
        return
    day, week = period_keys()
    correct = int(options[0] == row["correct_option"])
    created = now_local().isoformat()
    con.execute("UPDATE polls SET answered=1 WHERE poll_id=?", (poll_id,))
    con.execute("""
      INSERT OR IGNORE INTO answers
      (poll_id, session_id, user_id, question_id, answer_option, is_correct, day, week, created_at)
      VALUES(?,?,?,?,?,?,?,?,?)
    """, (poll_id, row["session_id"], user["id"], row["question_id"],
          options[0], correct, day, week, created))
    remember_user(con, user)
    progress = con.execute("""
      SELECT COUNT(*) AS answered, SUM(is_correct) AS points
      FROM answers WHERE session_id=?
    """, (row["session_id"],)).fetchone()
    total = con.execute("SELECT question_count FROM sessions WHERE id=?",
                        (row["session_id"],)).fetchone()["question_count"]
    if progress["answered"] >= total:
        send_text(user["id"], f"🎉 Viktorina yakunlandi!\nNatijangiz: {progress['points'] or 0}/{total} ball.\n\nKunlik reyting: /daily\nHaftalik reyting: /weekly")
    con.commit()

def publish_rankings(con):
    dt = now_local()
    if dt.hour < 23 or (dt.hour == 23 and dt.minute < 55):
        return
    day, week = period_keys(dt)
    for period, key in (("daily", day), ("weekly", week if dt.weekday() == 6 else None)):
        if key is None:
            continue
        marker = f"{period}:{key}"
        exists = con.execute("SELECT 1 FROM published WHERE period=?", (marker,)).fetchone()
        if exists:
            continue
        text = leaderboard(con, period)
        if period == "daily":
            text = "📊 BILIMDON QUIZ UZ\n" + text
        else:
            text = "📅 HAFTA YAKUNI\n" + text
        api("sendMessage", {"chat_id": CHANNEL_ID, "text": text})
        con.execute("INSERT OR IGNORE INTO published(period,published_at) VALUES(?,?)",
                    (marker, dt.isoformat()))
        con.commit()

def handle_message(con, message):
    chat = message.get("chat", {})
    user = message.get("from", {})
    if chat.get("type") != "private" or not user:
        return
    remember_user(con, user)
    text = (message.get("text") or "").strip().split()[0].lower() if message.get("text") else ""
    if text in ("/start", "/help"):
        send_text(chat["id"],
          "Assalomu alaykum! 🧠 Bilimdon Quiz UZ botiga xush kelibsiz.\n\n"
          "/quiz — 15 savolli viktorinani boshlash\n"
          "/daily — bugungi TOP-10\n"
          "/weekly — haftalik TOP-10\n"
          "/help — yordam")
    elif text == "/quiz":
        start_quiz(con, user)
    elif text == "/daily":
        send_text(chat["id"], leaderboard(con, "daily"))
    elif text == "/weekly":
        send_text(chat["id"], leaderboard(con, "weekly"))
    else:
        send_text(chat["id"], "Buyruqni tanlang: /quiz, /daily yoki /weekly")

def main():
    con = db()
    api("setMyCommands", {"commands": [
        {"command": "quiz", "description": "15 savolli viktorinani boshlash"},
        {"command": "daily", "description": "Kunlik TOP-10"},
        {"command": "weekly", "description": "Haftalik TOP-10"},
        {"command": "help", "description": "Yordam"}
    ]})
    offset = None
    print("Bilimdon scoring bot ishga tushdi.", flush=True)
    while True:
        try:
            publish_rankings(con)
            params = {"timeout": 25, "allowed_updates": ["message", "poll_answer"]}
            if offset is not None:
                params["offset"] = offset
            updates = api("getUpdates", params, timeout=35)
            for update in updates:
                offset = update["update_id"] + 1
                if "message" in update:
                    handle_message(con, update["message"])
                elif "poll_answer" in update:
                    handle_poll_answer(con, update["poll_answer"])
        except KeyboardInterrupt:
            break
        except Exception as exc:
            print(f"Xatolik: {exc}", flush=True)
            time.sleep(5)

if __name__ == "__main__":
    main()
