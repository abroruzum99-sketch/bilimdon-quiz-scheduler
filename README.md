# Bilimdon Quiz UZ — Telegram avtomatik viktorinalari

Kuniga ikki marta kanalga 10 tadan Telegram Quiz Poll yuboradi:
- 12:00 va 20:00, Toshkent vaqti (UTC+5)
- Har savolda 4 ta javob varianti
- Telegram javob berilgach to‘g‘ri javobni ko‘rsatadi
- Yuborilgan savollar tarixi saqlanadi; takror savollar yuborilmaydi

## Majburiy sozlash

1. Telegram bot @Bilimdon_Quiz_UZ kanalida administrator bo‘lib, xabar yuborish huquqiga ega bo‘lsin.
2. Repository → Settings → Secrets and variables → Actions → New repository secret.
3. BOT_TOKEN nomli secret yarating va BotFather tokenini qiymatiga kiriting. Tokenni chatga yoki kodga yozmang.
4. CHANNEL_ID nomli secret yarating; qiymati @Bilimdon_Quiz_UZ.
5. Actions sahifasida workflow ishga tushishiga ruxsat bering.

## Sinash

Actions → Daily Telegram quizzes → Run workflow. Har ishga tushirishda 10 ta savol yuboriladi.

## Savollar

questions.json ichida 140 ta o‘zbekcha savol bor. Har biri kategoriya, savol, 4 ta variant va to‘g‘ri javob indeksini o‘z ichiga oladi. Hozirgi baza 7 ta yuborish seansiga (3,5 kun) yetadi. Yangi savollarni shu faylga qo‘shib boring; mavjud ID larni o‘zgartirmang.

GitHub Actions jadvali band vaqtda bir necha daqiqaga kechikishi mumkin. GitHub Actions’ning bepul limitlari qo‘llanadi.
