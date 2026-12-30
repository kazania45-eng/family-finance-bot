"""
Вызов DeepSeek. Распознавание текста и чеков с иерархией категорий.
"""
import os
import json
import base64
from openai import OpenAI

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
  "category": "общая категория чека (продукты, wildberries, ozon, бытовая химия, косметика, одежда, дети, развлечения, транспорт, спорт, здоровье, жильё, связь, образование, подарки, прочее)",
  "description": "краткое описание",
  "items": [
    {
      "name": "название товара как в чеке",
      "normalized_name": "краткое название без бренда и объёма, например 'молоко'",
      "price": цена за единицу,
      "quantity": количество,
      "category": "подкатегория (мясо, рыба, овощи и фрукты, молочное, хлеб и выпечка, сладости, напитки, бакалея, заморозка, детское питание, стирка, уборка, посуда, бумага и гигиена, уход за кожей, декоративная, парфюм, волосы, взрослая, детская, обувь, аксессуары, кружки и секции, школа, развлечения, карманные деньги, канцелярия, кафе и рестораны, кино, подписки, игры, поездки, бензин, общественный, такси, парковка, ремонт авто, абонемент, экипировка, добавки, аптека, врачи, анализы, стоматология, квартира, электричество, интернет, ремонт, мебель, мобильная, курсы, книги, обучение, праздники, цветы, прочее)"
    }
  ]
}
Если что-то не видно — верни {"error": "не удалось разобрать"}."""


def _clean_json(content: str) -> dict:
    content = content.strip()
    if content.startswith("```"):
        content = content.strip("`")
        if content.startswith("json"):
            content = content[4:]
        content = content.strip()
    return json.loads(content)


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
        return _clean_json(resp.choices[0].message.content)
    except Exception as e:
        return {"error": str(e)}