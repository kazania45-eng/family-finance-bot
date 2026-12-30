"""
Вызов DeepSeek через OpenAI-совместимый клиент.
base_url перенаправляет запрос на api.deepseek.com — OpenAI не используется.
"""
import os
import json
from openai import OpenAI

client = OpenAI(
    api_key=os.getenv("DEEPSEEK_API_KEY"),
    base_url="https://api.deepseek.com",
)

SYSTEM_PROMPT = """Ты — финансовый помощник. Пользователь пишет текстом о трате или доходе.
Верни СТРОГО JSON без пояснений:
{"amount": число, "type": "expense" или "income", "category": "краткая категория", "description": "краткое описание"}
Пример: "потратил 500 на продукты" -> {"amount": 500, "type": "expense", "category": "продукты", "description": "продукты"}
Если непонятно — верни {"error": "не удалось разобрать"}."""


def parse_transaction(text: str) -> dict:
    """Разбирает свободный текст в структуру транзакции через DeepSeek."""
    try:
        resp = client.chat.completions.create(
            model="deepseek-chat",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            temperature=0,
        )
        content = resp.choices[0].message.content.strip()
        # Иногда модель оборачивает JSON в ```json ... ```
        if content.startswith("```"):
            content = content.strip("`").replace("json", "", 1).strip()
        return json.loads(content)
    except Exception as e:
        return {"error": str(e)}