"""
Вызов DeepSeek через OpenAI-совместимый клиент.
base_url перенаправляет запрос на api.deepseek.com — OpenAI не используется.
"""
import os
import json
import base64
from openai import OpenAI

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com",
    timeout=60.0,          # ← таймаут, чтобы бот не зависал навсегда
)

SYSTEM_PROMPT = """Ты — финансовый помощник. Пользователь пишет текстом о трате или доходе.
Верни СТРОГО JSON без пояснений:
{"amount": число, "type": "expense" или "income", "category": "краткая категория", "description": "краткое описание"}
Пример: "потратил 500 на продукты" -> {"amount": 500, "type": "expense", "category": "продукты", "description": "продукты"}
Если непонятно — верни {"error": "не удалось разобрать"}."""


def _clean_json(content: str) -> dict:
    """Убирает обёртку ```json ... ``` и парсит JSON."""
    content = content.strip()
    if content.startswith("```"):
        content = content.strip("`")
        if content.startswith("json"):
            content = content[4:]
        content = content.strip()
    return json.loads(content)


def parse_transaction(text: str) -> dict:
    """Разбирает свободный текст в структуру транзакции через DeepSeek."""
    try:
        resp = client.chat.completions.create(
            model="deepseek-flash",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            temperature=0,
        )
        content = resp.choices[0].message.content
        return _clean_json(content)
    except Exception as e:
        return {"error": str(e)}


def parse_receipt(image_bytes: bytes) -> dict:
    """Распознаёт чек по фото через DeepSeek Vision (deepseek-flash)."""
    b64 = base64.b64encode(image_bytes).decode()
    try:
        resp = client.chat.completions.create(
            model="deepseek-flash",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": (
                            "Это фото кассового чека. Извлеки данные и верни СТРОГО JSON без пояснений:\n"
                            '{"amount": число, "type": "expense", "category": "краткая категория", '
                            '"merchant": "магазин", "description": "краткое описание", '
                            '"items": [{"name": "товар", "price": число}]}\n'
                            "Если что-то не видно — верни {\"error\": \"не удалось разобрать\"}."
                        )},
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
                        },
                    ],
                }
            ],
            temperature=0,
        )
        content = resp.choices[0].message.content
        return _clean_json(content)
    except Exception as e:
        return {"error": str(e)}