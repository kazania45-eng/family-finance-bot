"""
Вызов DeepSeek: текст, чек, ручной ввод маркетплейсов + QR через proverkacheka.
"""
import os
import json
import base64
import io
import requests
from PIL import Image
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
{"amount": число, "type": "expense" или "income", "category": "краткая категория", "description": "краткое описание"}
Пример: "потратил 500 на продукты" -> {"amount": 500, "type": "expense", "category": "продукты", "description": "продукты"}
Если непонятно — верни {"error": "не удалось разобрать"}."""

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
      "for_whom": "я, муж, дочь, семья или пусто",
      "is_gift": true или false,
      "confidence": 0.0..1.0
    }
  ]
}
Подкатегории: Мясо и птица, Рыба и морепродукты, Молочные продукты и яйца, Сыры, Овощи и фрукты, Хлеб и выпечка, Крупы и макароны, Сладости, Напитки, Кофе и чай, Готовая еда, Орехи и сухофрукты, Бытовая химия, Стирка и уборка, Бумажная продукция, Посуда и кухонные принадлежности, Текстиль, Мебель и техника, Ремонт и инструменты, Косметика и уход, Одежда и обувь, Парикмахерская и салоны, Хобби, Книги, Личные покупки, Аптека и витамины, Врачи и обследования, Стоматология, Школа и образование, Художественная школа и кружки, Карманные деньги, Питомцы, Бензин, Такси, Общественный транспорт, Ремонт автомобиля, Парковка, Коммунальные услуги, Интернет и связь, Аренда или ипотека, Страхование, Налоги, Подписки, Кафе и рестораны, Доставка еды, Путешествия, Бассейн и спорт, Развлечения, Подарки, Непредвиденные расходы.
Если что-то не видно — верни {"error": "не удалось разобрать"}."""

MARKETPLACE_PROMPT = """Ты — финансовый помощник. Пользователь вручную вносит покупку с маркетплейса (Wildberries или Ozon).
Верни СТРОГО JSON без пояснений:
{
  "merchant": "Wildberries или Ozon",
  "amount": итоговая сумма,
  "type": "expense",
  "category": "общая категория (Одежда и обувь, Косметика и уход, Детские товары, Дом и быт, Электроника, Книги, Аксессуары, прочее)",
  "description": "краткое описание",
  "items": [
    {
      "name": "название товара",
      "normalized_name": "краткое название",
      "price": цена,
      "quantity": количество,
      "category": "подкатегория",
      "for_whom": "я, муж, дочь, семья или пусто",
      "is_gift": true или false
    }
  ]
}
Если непонятно — {"error": "не удалось разобрать"}."""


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


def extract_qr_from_image(image_bytes: bytes) -> str | None:
    """Пытается найти и декодировать QR-код на изображении."""
    try:
        img = Image.open(io.BytesIO(image_bytes)).convert("L")
        results = decode(img)
        for r in results:
            if r.type == "QRCODE":
                return r.data.decode("utf-8")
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
        items = []
        for it in receipt.get("items", []):
            name = it.get("name", "")
            # уточняем категорию по словарю
            guess = guess_category_from_rules(name.lower())
            items.append({
                "name": name,
                "normalized_name": name.lower().strip(),
                "price": float(it.get("price", 0)) / 100,
                "quantity": float(it.get("quantity", 1)),
                "category": guess or "прочее",
            })
        return {
            "amount": float(receipt.get("totalSum", 0)) / 100,
            "type": "expense",
            "merchant": receipt.get("user", ""),
            "category": "прочее",
            "description": receipt.get("user", ""),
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
        return _clean_json(resp.choices[0].message.content)
    except Exception as e:
        return {"error": str(e)}