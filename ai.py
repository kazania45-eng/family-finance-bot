"""
Вызов DeepSeek: текст, чек, ручной ввод маркетплейсов + QR через proverkacheka.
"""
import os
import json
import base64
import io
import requests
from PIL import Image, ImageOps, ImageEnhance
from pyzbar.pyzbar import decode
from openai import OpenAI

try:
    from db import CATEGORY_RULES
except Exception:
    CATEGORY_RULES = {}

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com",
    timeout=90.0,
)

SYSTEM_PROMPT = """Ты — финансовый помощник. Пользователь пишет текстом о трате или доходе.
Верни СТРОГО JSON без пояснений:
{
  "amount": число,
  "type": "expense" или "income",
  "category": "подкатегория из списка ниже",
  "description": "краткое описание",
  "for_whom": "я, муж, дочь, семья, питомец или пусто",
  "is_gift": true или false
}
Подкатегории: Мясо и птица, Рыба и морепродукты, Молочные продукты и яйца, Сыры, Овощи и фрукты, Хлеб и выпечка, Крупы и макароны, Сладости, Напитки, Алкоголь, Кофе и чай, Готовая еда, Орехи и сухофрукты, Бытовая химия, Стирка и уборка, Бумажная продукция, Посуда и кухонные принадлежности, Текстиль, Мебель и техника, Ремонт и инструменты, Косметика и уход, Одежда и обувь, Парикмахерская и салоны, Хобби, Книги, Личные покупки, Аптека и витамины, Врачи и обследования, Стоматология, Линзы и растворы, Школа и образование, Художественная школа и кружки, Карманные деньги, Питомцы, Бензин, Такси, Общественный транспорт, Ремонт автомобиля, Парковка, Коммунальные услуги, Интернет и связь, Аренда или ипотека, Страхование, Налоги, Подписки, Кафе и рестораны, Доставка еды, Путешествия, Бассейн и спорт, Развлечения, Подарки, Непредвиденные расходы, Обед на работе.
ПРАВИЛА:
1. Если указано «для дочери», «мужу», «себе», «питомцу» — заполняй for_whom (дочь, муж, я, питомец).
2. Если слово «подарок» — ставь category="Подарки" и is_gift=true.
3. Если непонятно — {"error": "не удалось разобрать"}."""

RECEIPT_PROMPT = """Ты — финансовый помощник. Это фото кассового чека.
Извлеки данные и верни СТРОГО JSON без пояснений:
{
  "amount": итоговая сумма чека,
  "type": "expense",
  "merchant": "название магазина",
  "category": "общая категория чека (Продукты питания, Дом и хозяйство, Личные расходы, Здоровье, Семья и образование, Питомцы, Транспорт, Жильё и обязательные платежи, Подписки, Отдых и досуг, прочее)",
  "description": "краткое описание",
  "items": [
    {
      "name": "название товара как в чеке",
      "normalized_name": "краткое название без бренда и объёма, например 'молоко'",
      "brand": "бренд/производитель, если виден",
      "unit": "л, кг, шт, упак и т.п.",
      "price": цена за единицу,
      "quantity": количество,
      "category": "подкатегория из списка ниже",
      "for_whom": "я, муж, дочь, семья, питомец или пусто",
      "is_gift": true или false,
      "confidence": 0.0..1.0
    }
  ]
}
Подкатегории: Мясо и птица, Рыба и морепродукты, Молочные продукты и яйца, Сыры, Овощи и фрукты, Хлеб и выпечка, Крупы и макароны, Сладости, Напитки, Алкоголь, Кофе и чай, Готовая еда, Орехи и сухофрукты, Бытовая химия, Стирка и уборка, Бумажная продукция, Посуда и кухонные принадлежности, Текстиль, Мебель и техника, Ремонт и инструменты, Косметика и уход, Одежда и обувь, Парикмахерская и салоны, Хобби, Книги, Личные покупки, Аптека и витамины, Врачи и обследования, Стоматология, Линзы и растворы, Школа и образование, Художественная школа и кружки, Карманные деньги, Питомцы, Бензин, Такси, Общественный транспорт, Ремонт автомобиля, Парковка, Коммунальные услуги, Интернет и связь, Аренда или ипотека, Страхование, Налоги, Подписки, Кафе и рестораны, Доставка еды, Путешествия, Бассейн и спорт, Развлечения, Подарки, Обед на работе, Непредвиденные расходы.
Если что-то не видно — верни {"error": "не удалось разобрать"}."""

MARKETPLACE_PROMPT = """Ты — финансовый помощник. Пользователь вручную вносит покупку с маркетплейса (Wildberries или Ozon).
Верни СТРОГО JSON без пояснений:
{
  "merchant": "Wildberries или Ozon",
  "amount": итоговая сумма,
  "type": "expense",
  "category": "общая категория (Одежда и обувь, Косметика и уход, Детские товары, Дом и быт, Электроника, Книги, Аксессуары, Подарки, прочее)",
  "description": "краткое описание",
  "for_whom": "я, муж, дочь, семья, питомец или пусто",
  "is_gift": true или false,
  "items": [
    {
      "name": "название товара",
      "normalized_name": "краткое название",
      "price": цена,
      "quantity": количество,
      "category": "подкатегория (если это подарок — Подарки)",
      "for_whom": "я, муж, дочь, семья, питомец или пусто",
      "is_gift": true или false
    }
  ]
}
ПРАВИЛА:
1. Если в тексте есть слово «подарок» или «подарк» — ставь category="Подарки" и is_gift=true.
2. Если указано «дочери», «мужу», «себе», «питомцу» — заполняй for_whom соответствующим значением (дочь, муж, я, питомец).
3. Если это подарок и указано кому — for_whom тоже заполняй (например, «подарок дочери» → is_gift=true, for_whom="дочь").
4. Если непонятно — {"error": "не удалось разобрать"}."""


def _clean_json(content: str) -> dict:
    content = content.strip()
    if content.startswith("```"):
        content = content.strip("`")
        if content.startswith("json"):
            content = content[4:]
        content = content.strip()
    return json.loads(content)


def guess_category_from_rules(normalized_name: str) -> str | None:
    name = (normalized_name or "").lower()
    for keyword, cat in CATEGORY_RULES.items():
        if keyword in name:
            return cat
    return None


def _try_decode(img: Image.Image) -> str | None:
    results = decode(img)
    for r in results:
        if r.type == "QRCODE":
            return r.data.decode("utf-8")
    return None


def extract_qr_from_image(image_bytes: bytes) -> str | None:
    """Пытается найти и декодировать QR-код: оригинал → увеличенное → контрастное."""
    try:
        img = Image.open(io.BytesIO(image_bytes))
        gray = img.convert("L")
        qr = _try_decode(gray)
        if qr:
            return qr

        # Увеличение в 2 раза
        big = gray.resize((gray.width * 2, gray.height * 2))
        qr = _try_decode(big)
        if qr:
            return qr

        # Контраст + резкость
        enh = ImageEnhance.Contrast(gray).enhance(2.0)
        enh = ImageEnhance.Sharpness(enh).enhance(2.0)
        qr = _try_decode(enh)
        if qr:
            return qr
    except Exception:
        pass
    return None


def parse_receipt_via_qr(qr_string: str) -> dict:
    """Отправляет QR-строку в proverkacheka.com и возвращает данные чека."""
    token = os.getenv("PROVERKACHEKA_TOKEN")
    if not token:
        return {"error": "no_token"}
    try:
        resp = requests.post(
            "https://proverkacheka.com/api/v1/check/get",
            json={"token": token, "qrraw": qr_string},
            timeout=30,
        )
        data = resp.json()
        if data.get("code") != 1:
            return {"error": str(data.get("data", "api_error"))}
        receipt = data.get("data", {}).get("json", {})
        user = receipt.get("user", "") or ""
        low_user = user.lower()
        merchant = user
        if "ozon" in low_user or "озон" in low_user:
            merchant = "Ozon"
        elif "wildberries" in low_user or "вайлдберриз" in low_user or "вб" in low_user:
            merchant = "Wildberries"

        items = []
        cats = {}
        for it in receipt.get("items", []):
            name = it.get("name", "")
            guess = guess_category_from_rules(name.lower()) or "прочее"
            price = float(it.get("price", 0)) / 100
            qty = float(it.get("quantity", 1))
            cats[guess] = cats.get(guess, 0) + price * qty
            items.append({
                "name": name,
                "normalized_name": name.lower().strip(),
                "price": price,
                "quantity": qty,
                "category": guess,
            })
        if len(cats) == 1:
            common_cat = next(iter(cats))
        elif len(cats) > 1:
            common_cat = "смешанное"
        else:
            common_cat = "прочее"

        return {
            "amount": float(receipt.get("totalSum", 0)) / 100,
            "type": "expense",
            "merchant": merchant,
            "category": common_cat,
            "description": user,
            "items": items,
        }
    except Exception as e:
        return {"error": str(e)}


def parse_transaction(text: str) -> dict:
    try:
        resp = client.chat.completions.create(
            model="deepseek-flash",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            temperature=0,
        )
        return _clean_json(resp.choices[0].message.content)
    except Exception as e:
        return {"error": str(e)}


def parse_receipt(image_bytes: bytes) -> dict:
    """Распознаёт чек через DeepSeek Vision (fallback)."""
    b64 = base64.b64encode(image_bytes).decode()
    try:
        resp = client.chat.completions.create(
            model="deepseek-flash",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": RECEIPT_PROMPT},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
                        },
                    ],
                }
            ],
            temperature=0,
        )
        data = _clean_json(resp.choices[0].message.content)
        for it in data.get("items") or []:
            if not it.get("category") or it.get("category") == "прочее":
                guess = guess_category_from_rules(it.get("normalized_name") or it.get("name") or "")
                if guess:
                    it["category"] = guess
                    it["confidence"] = max(float(it.get("confidence") or 0.5), 0.8)
        return data
    except Exception as e:
        return {"error": str(e)}


def parse_marketplace_text(text: str) -> dict:
    try:
        resp = client.chat.completions.create(
            model="deepseek-flash",
            messages=[
                {"role": "system", "content": MARKETPLACE_PROMPT},
                {"role": "user", "content": text},
            ],
            temperature=0,
        )
        data = _clean_json(resp.choices[0].message.content)
        low = text.lower()
        if "подар" in low:
            data["is_gift"] = True
            if data.get("category") in (None, "", "прочее"):
                data["category"] = "Подарки"
            for it in data.get("items") or []:
                it["is_gift"] = True
                if it.get("category") in (None, "", "прочее"):
                    it["category"] = "Подарки"
        return data
    except Exception as e:
        return {"error": str(e)}