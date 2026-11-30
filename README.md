# Bilimdon Quiz UZ — Telegram avtomatik viktorinalari

Kuniga ikki marta kanalga 10 tadan Telegram Quiz Poll yuboradi:
- 12:00 va 20:00, Toshkent vaqti (UTC+5)
- Har savolda 4 ta javob varianti
- Telegram javob berilgach to‘g‘ri javobni ko‘rsatadi
- Yuborilgan savollar tarixi saqlanadi; takror savollar yuborilmaydi
- Savollar zaxirasi kamayganda Gemini AI yangi o‘zbekcha savollar yaratadi va bazaga avtomatik qo‘shadi

## Majburiy sozlash

1. Telegram bot @Bilimdon_Quiz_UZ kanalida administrator bo‘lib, xabar yuborish huquqiga ega bo‘lsin.
2. Repository → Settings → Secrets and variables → Actions → New repository secret.
3. BOT_TOKEN nomli secret yarating va BotFather tokenini qiymatiga kiriting. Tokenni chatga yoki kodga yozmang.
4. CHANNEL_ID nomli secret yarating; qiymati @Bilimdon_Quiz_UZ.
5. Google AI Studio orqali bepul Gemini API kalitini oling: https://aistudio.google.com/app/apikey
6. GEMINI_API_KEY nomli yangi GitHub Actions secret yarating va Gemini kalitini shu yerga kiriting. Kalitni chatga yoki kodga yozmang.
7. Actions sahifasida workflow ishga tushishiga ruxsat bering.

## Ishlash tartibi

Dastlab questions.json dagi mavjud savollardan foydalanadi. Ishlatilmagan savollar 30 tadan kamayganda Gemini AI yangi savollar yaratib bazaga qo‘shadi. Yangi savollar va yuborilgan savollar tarixi GitHub repository’ga avtomatik saqlanadi. Savollar 7 ta mavzu bo‘yicha aralashtiriladi.

## Sinash

Actions → Daily Telegram quizzes → Run workflow. Har ishga tushirishda 10 ta savol yuboriladi.

GitHub Actions jadvali band vaqtda bir necha daqiqaga kechikishi mumkin. Gemini API bepul tarifida model va so‘rovlar uchun limitlar mavjud; limitga yetilsa savol yaratish keyingi ishga tushirishgacha muvaffaqiyatsiz bo‘lishi mumkin.
