# 🤖 Telegram AI Quiz Bot

Word, PDF, rasm (JPG/PNG) yoki oddiy matndagi testlarni avtomatik aniqlab,
Telegram Quiz Poll formatiga o'tkazuvchi bot.

## 📁 Loyiha tuzilishi

```
quizbot/
├── config/
│   ├── __init__.py
│   └── config.py          # .env dan sozlamalarni o'qish
├── database/
│   ├── __init__.py
│   ├── db.py               # SQLite bilan asinxron ishlash (aiosqlite)
│   └── models.py           # Domain modellari (QuizQuestion, QuizBatch, UserRecord)
├── handlers/
│   ├── __init__.py
│   ├── start.py            # /start va asosiy menyu
│   └── quiz.py             # Fayl qabul qilish, tasdiqlash, Poll yuborish
├── services/
│   ├── __init__.py
│   ├── file_parser.py      # DOCX/PDF/matndan matn ajratish
│   ├── ocr_service.py      # Rasmdan matn ajratish (Tesseract OCR)
│   ├── ai_service.py       # AI orqali savollarni JSON'ga aylantirish
│   └── quiz_service.py     # Yuqoridagilarni birlashtiruvchi orkestrator
├── utils/
│   ├── __init__.py
│   ├── logger.py           # Logging konfiguratsiyasi
│   ├── keyboards.py        # Inline klaviaturalar
│   └── states.py           # aiogram FSM holatlari
├── main.py                 # Kirish nuqtasi
├── requirements.txt
├── .env.example
└── README.md
```

## ⚙️ O'rnatish

### 1. Repozitoriyani klonlash va virtual muhit yaratish

```bash
python3.12 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Tesseract OCR o'rnatish (rasm orqali test yuklash uchun zarur)

**Ubuntu/Debian:**
```bash
sudo apt-get install tesseract-ocr tesseract-ocr-uzb tesseract-ocr-rus
```

**macOS:**
```bash
brew install tesseract tesseract-lang
```

**Windows:**
[Tesseract installer](https://github.com/UB-Mannheim/tesseract/wiki) orqali
o'rnating va `.env` faylida `TESSERACT_CMD` ni to'g'ri manzilga o'rnating.

### 3. `.env` faylini sozlash

```bash
cp .env.example .env
```

`.env` faylini oching va quyidagilarni to'ldiring:

- `BOT_TOKEN` — [@BotFather](https://t.me/BotFather) orqali olingan token
- `AI_API_KEY` — OpenAI API kaliti
- `AI_MODEL` — foydalanish uchun model (masalan, `gpt-4o-mini`)

### 4. Botni ishga tushirish

```bash
python main.py
```

## 🧩 Kengaytirish

### Yangi AI provayder qo'shish (masalan, Claude)

`services/ai_service.py` faylida `AIProvider` abstrakt klassidan meros oluvchi
yangi klass yarating (masalan, `ClaudeProvider`) va `generate_json` metodini
amalga oshiring. So'ng `main.py`da provayder tanlash logikasiga qo'shing:

```python
elif config.ai.provider == "claude":
    ai_provider = ClaudeProvider(api_key=config.ai.api_key, model=config.ai.model)
```

### Yangi fayl formatini qo'llab-quvvatlash

`services/file_parser.py` ga yangi `parse_xxx` metod qo'shing va
`services/quiz_service.py` da mos `build_batch_from_xxx` metodini yarating,
so'ng `handlers/quiz.py` da mos handler qo'shing.

## 📋 Ishlash printsipi

1. **`/start`** — foydalanuvchi ro'yxatdan o'tadi, asosiy menyu chiqadi.
2. **"Test yaratish"** — bot foydalanuvchidan fayl yoki matn kutadi.
3. **Fayldan matn ajratish** — DOCX/PDF/rasm turiga qarab tegishli servis
   ishga tushadi (`FileParserService` yoki `OCRService`).
4. **AI tahlili** — `QuizExtractionService` xom matnni AI'ga yuborib,
   tuzilgan JSON (savol, variantlar, to'g'ri javob) qaytaradi.
5. **Oldindan ko'rish** — nechta savol topilgani va namuna ko'rsatiladi,
   foydalanuvchi ✅/❌ orqali tasdiqlaydi.
6. **Quiz yuborish** — tasdiqlangach, har bir savol alohida
   `bot.send_poll(..., type="quiz")` orqali yuboriladi.

## ⚠️ Eslatmalar

- Telegram Quiz Poll cheklovlari: savol matni ≤ 300 belgi, variantlar 2–10 ta,
  har bir variant ≤ 100 belgi. Bu shartlarga mos kelmagan savollar avtomatik
  o'tkazib yuboriladi (foydalanuvchiga sababi ko'rsatiladi).
- Juda uzun hujjatlar avtomatik bo'laklarga bo'linib, AI'ga ketma-ket
  yuboriladi (`QuizExtractionService._split_into_chunks`).
- Skanerlangan (rasm sifatidagi) PDF fayllarda matn topilmasa, foydalanuvchiga
  uni JPG/PNG sifatida yuborish tavsiya etiladi (OCR orqali o'qish uchun).
