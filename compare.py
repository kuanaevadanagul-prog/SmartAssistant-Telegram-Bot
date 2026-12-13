
import json
import os
import re
import time
import urllib.request
import urllib.error
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

PROMPT_FILE = BASE_DIR / "system_prompt.txt"
TEST_FILE = BASE_DIR / "test_cases.md"
OUTPUT_FILE = BASE_DIR / "comparison.md"

MODEL = "nvidia/nemotron-3.5-super-vl:free"
API_URL = "https://openrouter.ai/api/v1/chat/completions"

# Три сложных теста из test_cases.md
SELECTED_TESTS = (7, 8, 10)


def read_questions():
    text = TEST_FILE.read_text(encoding="utf-8")
    questions = []

    for number in SELECTED_TESTS:
        section = re.search(
            rf"###\s*Тест\s+{number}\..*?(?=###\s*Тест\s+\d+\.|\Z)",
            text,
            flags=re.DOTALL | re.IGNORECASE,
        )

        if not section:
            raise ValueError(f"Не найден тест {number} в test_cases.md")

        match = re.search(
            r"\*\*Вопрос:\*\*\s*(.+)",
            section.group(0)
        )

        if not match:
            raise ValueError(f"В тесте {number} не найден вопрос")

        questions.append((number, match.group(1).strip()))

    return questions


def call_openrouter(api_key, system_prompt, question, effort):
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question},
        ],
        "reasoning": {"effort": effort},
        "include_reasoning": True,
        "max_tokens": 1200,
    }

    request = urllib.request.Request(
        API_URL,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://openrouter.ai/",
            "X-Title": "Aroma Cafe reasoning comparison",
        },
        method="POST",
    )

    started = time.perf_counter()

    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            raw = response.read().decode("utf-8")

        elapsed = time.perf_counter() - started
        data = json.loads(raw)

        message = data["choices"][0]["message"]
        usage = data.get("usage") or {}

        answer = message.get("content") or ""
        reasoning = message.get("reasoning") or ""

        if isinstance(answer, list):
            answer = "\n".join(
                part.get("text", "")
                for part in answer
                if isinstance(part, dict)
            )

        if not isinstance(reasoning, str):
            reasoning = json.dumps(reasoning, ensure_ascii=False)

        return {        
            "answer": answer.strip() or "Ответ не получен",
            "reasoning": reasoning.strip() or "Поле reasoning не возвращено",
            "seconds": round(elapsed, 2),
            "tokens": usage.get("total_tokens", "нет данных"),
            "error": "",
        }

    except urllib.error.HTTPError as error:
        elapsed = time.perf_counter() - started
        details = error.read().decode("utf-8", errors="replace")
        return {
            "answer": "Запрос завершился ошибкой",
            "reasoning": "Нет данных",
            "seconds": round(elapsed, 2),
            "tokens": "нет данных",
            "error": f"HTTP {error.code}: {details}",
        }

    except Exception as error:
        elapsed = time.perf_counter() - started
        return {
            "answer": "Запрос завершился ошибкой",
            "reasoning": "Нет данных",
            "seconds": round(elapsed, 2),
            "tokens": "нет данных",
            "error": str(error),
        }   


   
        

def md_cell(value):
    return (
        str(value)
        .replace("|", r"\|")
        .replace("\r\n", "\n")
        .replace("\n", "<br>")
    )

def main():
    load_dotenv(BASE_DIR / ".env")

    api_key = os.getenv("OPENROUTER_API_KEY")

    if not api_key:
        raise ValueError(
            "В .env не найден OPENROUTER_API_KEY"
        )

    if not PROMPT_FILE.exists():
        raise FileNotFoundError("Не найден system_prompt.txt")

    if not TEST_FILE.exists():
        raise FileNotFoundError("Не найден test_cases.md")

    system_prompt = PROMPT_FILE.read_text(encoding="utf-8").strip()
    questions = read_questions()

    results = []

    print("Начинаю сравнение. Будет ровно 6 запросов.")

    for number, question in questions:
        for effort in ("none", "high"):
            print(f"Тест {number}, режим {effort}...")

            result = call_openrouter(
                api_key,
                system_prompt,
                question,
                effort,
            )

            results.append({
                "test": number,
                "question": question,
                "effort": effort,
                **result,
            })

            if result["error"]:
                print("Ошибка запроса:", result["error"])
            else:
                print("Готово. Время:", result["seconds"], "сек.")

    lines = [
        "# Сравнение режимов рассуждения — Aroma Cafe",
        "",
        f"**Модель:** `{MODEL}`",
        "",
        "**Количество запланированных запросов:** 6",
        "",
        "**Режимы:** `none` и `high`",
        "",
        "## Результаты",
        "",
        "| Тест | Вопрос | Режим | Время (сек.) | Токены | Ответ | Рассуждение (message.reasoning) |",
        "|---|---|---|---:|---:|---|---|",
    ]

    for item in results:
        lines.append(
            "| "
            + " | ".join([
                md_cell(item["test"]),
                md_cell(item["question"]),
                md_cell(item["effort"]),
                md_cell(item["seconds"]),
                md_cell(item["tokens"]),
                md_cell(item["answer"]),
                md_cell(item["reasoning"]),
            ])
            + " |"
        )

        if item["error"]:
            lines.extend([
                "",
                f"**Ошибка теста {item['test']} ({item['effort']}):**",
                item["error"],
                "",
            ])

    OUTPUT_FILE.write_text("\n".join(lines), encoding="utf-8")

    print()
    print("Сравнение завершено.")
    print("Всего выполнено попыток:", len(results))
    print("Отчёт сохранён в comparison.md")


if __name__ == "__main__":
    main()
