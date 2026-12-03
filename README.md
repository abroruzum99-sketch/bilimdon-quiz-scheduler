# Bilimdon Quiz UZ

Telegram kanal va shaxsiy bot orqali o‘zbek tilidagi 15 savolli viktorina loyihasi.

**Shior:** “Bilimingizni sinang, zakovatingizni namoyon eting!”

- Kanal: https://t.me/Bilimdon_Quiz_UZ
- Bot: https://t.me/AqilvoyBilimdonQuizUzBot

## Ishlash arxitekturasi

Production ish muhiti Supabase Edge Function + PostgreSQL + Supabase Cron asosida ishlaydi.

- Edge Function: `bilimdon-quiz`
- Database schema: `bilimdon`
- Storage bucket: `bilimdon-images` (public, PNG/JPG/WEBP, 5 MB gacha)
- Telegram bot webhook: `/functions/v1/bilimdon-quiz`
- Kanal viktorinalari anonim Telegram Quiz Poll ko‘rinishida.
- Shaxsiy viktorinalar bot chatida o‘tkaziladi va rasmiy reytingga qo‘shiladi.
- Kanalda qatnashish uchun botni boshlash shart emas; shaxsiy TOP-10 uchun botda viktorinani yakunlash kerak.

## Kontent va jadval

Savollar bazasida 7 yo‘nalish bo‘yicha 140 ta faol savol bor (har birida 20 tadan):

- Tarix
- Geografiya
- Umumiy bilimlar
- Fan va texnika
- Mantiqiy savollar
- Sport
- Adabiyot

Rejalashtirilgan kanal postlari (Toshkent vaqti, UTC+5):

| Vaqt | Kontent |
|---|---|
| 09:00 | Kun savoli |
| 12:00 | 15 savolli kanal viktorinasi |
| 18:00 | Kechki viktorina eslatmasi |
| 20:00 | 15 savolli kanal viktorinasi |
| 23:55 | Kunlik TOP-10 |
| Yakshanba 23:55 | Haftalik TOP-10 |

Har bir shaxsiy viktorinada 15 savol, har bir to‘g‘ri javob 1 ball. Kanal viktorinalari anonim bo‘lgani uchun shaxsiy reytingga kiritilmaydi.

## Rasmlar

Savol yozuvida `image_url` maydoni ishlatiladi. Viktorina tanlash kodi bir 15 savolli to‘plamga ko‘pi bilan 2 ta rasmli savol tanlaydi; qolgan savollar matnli bo‘ladi. Rasm ichida matn, harf, raqam, logo yoki watermark bo‘lmasligi kerak.

Storage bucket tayyor, ammo savollarga rasm fayllari hali yuklanib biriktirilmagan.

## Ma’lumotlar xavfsizligi

- `bilimdon` sxemasidagi jadvallarda RLS yoqilgan.
- Bot ma’lumotlar bazasiga faqat server tomondagi service role orqali murojaat qiladi.
- Telegram bot tokeni va webhook maxfiy kaliti Supabase Functions Secrets ichida saqlanadi.
- Hech qanday token yoki service-role kalitini GitHub, kod yoki chatga joylamang.

## Reyting va hisoblash

Shaxsiy viktorina javoblari `bilimdon.answers` jadvalida saqlanadi. Natijalar PostgreSQL ichidagi `bilimdon.recalculate_session_score(uuid)` funksiyasi orqali sessiya darajasida qayta hisoblanadi. Bu parallel javoblar kelganda ball yo‘qolib qolishining oldini oladi.

Kunlik va haftalik TOP-10 tugallangan shaxsiy viktorinalar natijalaridan hisoblanadi.

## Ishga tushirish va tekshirish

1. Supabase Dashboard: https://supabase.com/dashboard/project/wbciaycoopdpdcutrviw
2. Edge Functions bo‘limida `bilimdon-quiz` funksiyasi holatini tekshiring.
3. Database → Cron bo‘limida yuqoridagi vazifalar faol ekanini tekshiring.
4. Function Secrets ichida `TELEGRAM_BOT_TOKEN` va `TELEGRAM_WEBHOOK_SECRET` mavjud bo‘lishi kerak.
5. Botda `/start` va `/quiz` buyruqlarini sinang.

Cron so‘rovlari 30 soniyagacha kutish bilan yuboriladi. Cron jadvalidagi “succeeded” holati faqat SQL vazifasi ishga tushganini bildiradi; haqiqiy HTTP natijasini `net._http_response` jadvalidagi status_code orqali tekshiring.

## Eslatma

Production kod Supabase Edge Function ichida joylashgan. Ushbu README arxitektura va amaldagi sozlamalarni hujjatlashtiradi; maxfiy kalitlar repozitoriyga kiritilmaydi.
