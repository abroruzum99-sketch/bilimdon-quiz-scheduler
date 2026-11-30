import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BOT_TOKEN = os.environ["BOT_TOKEN"]
CHANNEL_ID = os.getenv("CHANNEL_ID", "@Bilimdon_Quiz_UZ")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
BANK = Path("questions.json")
STATE = Path("used_questions.json")
CATEGORIES = [
    "Tarix", "Geografiya", "Umumiy bilimlar", "Fan va texnika",
    "Mantiqiy savollar", "Sport", "Adabiyot"
]
TARGET_AVAILABLE = 45


def api(method, payload):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
    data = urllib.parse.urlencode(payload).encode()
    req = urllib.request.Request(url, data=data)
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            result = json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Telegram API {method} returned HTTP {exc.code}: {detail}") from None
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API {method} failed: {result}")
    return result["result"]


def normalize(text):
    return re.sub(r"\s+", " ", text.casefold()).strip()


CATEGORY_STYLE = {
    "Tarix": "🏛️ TARIX",
    "Geografiya": "🌍 GEOGRAFIYA",
    "Umumiy bilimlar": "🧠 UMUMIY BILIMLAR",
    "Fan va texnika": "🔬 FAN VA TEXNIKA",
    "Mantiqiy savollar": "🧩 MANTIQIY SAVOLLAR",
    "Sport": "🏆 SPORT",
    "Adabiyot": "📚 ADABIYOT",
}


def format_explanation(text):
    # Telegram quiz izohi 200 belgidan oshmasligi kerak.
    body = re.sub(r"^\s*💡\s*", "", str(text or "")).strip()
    prefix = "💡 BILIB OLING\n"
    limit = 200 - len(prefix)
    if len(body) > limit:
        shortened = body[:limit + 1]
        body = shortened.rsplit(" ", 1)[0].rstrip(" .,!?:;") if " " in shortened else shortened[:limit]
    return prefix + body


def question_tokens(text):
    words = re.findall(r"[a-zA-ZА-Яа-яЁёЎўҚқҒғҲҳ0-9]+", normalize(text))
    stop = {"qaysi", "qanday", "necha", "nima", "haqida", "bo‘lgan", "bo'lgan"}
    return {word for word in words if len(word) > 2 and word not in stop}


def is_near_duplicate(question, known_questions):
    tokens = question_tokens(question)
    if len(tokens) < 4:
        return False
    for previous in known_questions:
        other = question_tokens(previous)
        if len(other) < 4:
            continue
        similarity = len(tokens & other) / len(tokens | other)
        if similarity >= 0.82:
            return True
    return False


def generate_questions(existing, count):
    if not GEMINI_API_KEY:
        raise RuntimeError(
            "Savollar zaxirasi kamaydi. Avtomatik yangi savollar yaratish uchun "
            "GitHub Actions secret GEMINI_API_KEY ni sozlang."
        )

    known = {normalize(q["question"]) for q in existing}
    known_questions = [q["question"] for q in existing]
    prompt = f"""
O‘zbek tilida aynan {count} ta yangi, fakt jihatdan aniq va qiziqarli viktorina savoli tuz.
Mavzularni teng aralashtir: Tarix, Geografiya, Umumiy bilimlar, Fan va texnika,
Mantiqiy savollar, Sport, Adabiyot. Qiyinlik darajalari oson, o‘rta va qiyin bo‘lsin; har bir savolga difficulty maydonida aynan shu uch qiymatdan birini yoz.
Har savolda 4 ta qisqa, bir-biridan farqli javob varianti bo‘lsin.
Savol matnini qiziqarli, tabiiy va mazmunli tuz: kerak bo‘lsa, 1 jumlalik tarixiy,
ilmiy yoki hayotiy kontekst bilan boshlagin, keyin aniq savol ber. Ortiqcha kirish
va sun’iy dramatizatsiyadan qoch. Telegram uchun savol matni 300 belgidan oshmasin.
Faqat bitta javob to‘g‘ri bo‘lsin. Har savol uchun o‘zbek tilida 1-2 jumlalik
aniq va foydali explanation yoz; unda faqat javobni takrorlama, nima sababdan
to‘g‘ri ekanini va imkon bo‘lsa bitta esda qolarli faktni tushuntir.
Noaniq, bahsli, eskirishi mumkin bo‘lgan va javobi kontekstga bog‘liq savollarni
ishlatma. O‘zbek imlosiga rioya qil.
Quyidagi savollarga mazmunan ham o‘xshash yoki takror savollar tuzma:
{json.dumps(sorted(known), ensure_ascii=False)}

Faqat quyidagi JSON massivini qaytar, izoh va markdown qo‘shma:
[
  {{
    "category": "Tarix",
    "question": "Savol matni?",
    "options": ["A", "B", "C", "D"],
    "answer": 0,
    "explanation": "To‘g‘ri javobning qisqa izohi.",
    "difficulty": "oson"
  }}
]
answer 0 dan 3 gacha bo‘lgan to‘g‘ri variant indeksi.
"""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.75,
            "responseMimeType": "application/json",
            "maxOutputTokens": 8000
        }
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": GEMINI_API_KEY
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            result = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Gemini API returned HTTP {exc.code}: {detail[:1200]}") from None
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Gemini API bilan ulanishda xato: {exc.reason}") from None

    try:
        raw = result["candidates"][0]["content"]["parts"][0]["text"]
        raw = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw, flags=re.I)
        generated = json.loads(raw)
    except (KeyError, IndexError, TypeError, json.JSONDecodeError):
        raise RuntimeError("Gemini javobi JSON formatida emas; keyingi ishga tushirishda qayta uriniladi.") from None

    if not isinstance(generated, list):
        raise RuntimeError("Gemini savollar ro‘yxatini qaytarmadi.")

    added = []
    for item in generated:
        if not isinstance(item, dict):
            continue
        category = item.get("category")
        question = item.get("question")
        options = item.get("options")
        answer = item.get("answer")
        explanation = item.get("explanation", "")
        difficulty = item.get("difficulty", "")
        if category not in CATEGORIES or not isinstance(question, str) or len(question.strip()) < 12:
            continue
        if not isinstance(options, list) or len(options) != 4 or not all(isinstance(x, str) and x.strip() for x in options):
            continue
        if len({normalize(x) for x in options}) != 4:
            continue
        if not isinstance(answer, int) or isinstance(answer, bool) or answer not in range(4):
            continue
        if not isinstance(explanation, str) or not explanation.strip():
            continue
        if difficulty not in ("oson", "orta", "qiyin"):
            continue
        key = normalize(question)
        if key in known or is_near_duplicate(question, known_questions):
            continue
        qid = "ai-" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]
        added.append({
            "id": qid,
            "category": category,
            "question": question.strip(),
            "options": [x.strip() for x in options],
            "answer": answer,
            "explanation": explanation.strip()[:200],
            "difficulty": difficulty
        })
        known.add(key)
        known_questions.append(question)

    if len(added) < count:
        raise RuntimeError(
            f"AI {count} ta yangi savol so‘ralganida faqat {len(added)} ta yaroqli savol berdi. "
            "Hech qanday savol yuborilmadi; keyingi ishga tushirishda qayta uriniladi."
        )
    return added


def main():
    bank = json.loads(BANK.read_text(encoding="utf-8"))
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {"used": []}
    used = set(state.get("used", []))
    available = [q for q in bank if q["id"] not in used]

    if len(available) < TARGET_AVAILABLE:
        needed = TARGET_AVAILABLE - len(available)
        fresh = generate_questions(bank, needed)
        bank.extend(fresh)
        BANK.write_text(json.dumps(bank, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        available.extend(fresh)
        print(f"AI avtomatik ravishda {len(fresh)} ta yangi savol yaratdi.")

    # Kanal reaksiyalarini yoqish (botda kanal sozlamalarini o‘zgartirish huquqi bo‘lishi kerak).
    try:
        api("setChatAvailableReactions", {
            "chat_id": CHANNEL_ID,
            "available_reactions": json.dumps([
                {"type": "emoji", "emoji": "👍"},
                {"type": "emoji", "emoji": "❤️"},
                {"type": "emoji", "emoji": "🔥"},
                {"type": "emoji", "emoji": "🤔"},
                {"type": "emoji", "emoji": "👏"}
            ], ensure_ascii=False)
        })
        print("Kanal reaksiyalari yangilandi.")
    except RuntimeError as exc:
        print(f"Reaksiyalarni avtomatik sozlab bo‘lmadi (admin huquqlarini tekshiring): {exc}")

    now = datetime.now(timezone.utc)
    slot = "lunch" if now.hour < 12 else "evening"
    rng = __import__("random").Random(now.strftime("%Y-%m-%d") + slot)
    # Har postda turli darajalar aralash bo‘lishi uchun 3/4/3 nisbatda tanlaymiz.
    levels = {"oson": [], "orta": [], "qiyin": []}
    for question in available:
        level = question.get("difficulty", "orta")
        levels[level if level in levels else "orta"].append(question)
    batch = []
    for level, amount in (("oson", 4), ("orta", 7), ("qiyin", 4)):
        rng.shuffle(levels[level])
        batch.extend(levels[level][:amount])
    if len(batch) < 15:
        selected = {q["id"] for q in batch}
        remainder = [q for q in available if q["id"] not in selected]
        rng.shuffle(remainder)
        batch.extend(remainder[:15 - len(batch)])
    rng.shuffle(batch)

    for q in batch[:15]:
        api("sendPoll", {
            "chat_id": CHANNEL_ID,
            "question": f'{CATEGORY_STYLE.get(q["category"], q["category"].upper())}\n❓ {q["question"]}',
            "options": json.dumps(q["options"], ensure_ascii=False),
            "type": "quiz",
            "correct_option_id": str(q["answer"]),
            "is_anonymous": "true",
            "allows_multiple_answers": "false",
            "explanation": format_explanation(q.get("explanation") or f'To‘g‘ri javob: {q["options"][q["answer"]]}')
        })
        used.add(q["id"])
        STATE.write_text(
            json.dumps({"used": sorted(used)}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8"
        )
        print(f'Sent {q["id"]}: {q["question"]}')


if __name__ == "__main__":
    main()
