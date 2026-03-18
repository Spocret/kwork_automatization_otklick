"""
Pre-filtering logic for Kwork projects.
Discards by stop-words and min budget; keeps only keyword-matching projects.
"""
import re
from typing import Any

# Defaults (A/B/C/E: Python, боты, веб, AI) — can be overridden by passing explicit lists
DEFAULT_KEYWORDS = [
    "python", "питон", "скрипт", "автоматизация", "парсер", "парсинг",
    "бот", "telegram", "телеграм", "верстка", "вёрстка", "фронтенд", "frontend",
    "html", "css", "javascript", "api", "django", "fastapi", "flask",
    "ai", "нейросет", "chatgpt", "openai", "llm", "чат-бот", "чат бот", "интеграция",
]
DEFAULT_STOP_WORDS = [
    "студенческая работа", "курсовая", "диплом", "реферат", "копирайтинг", "копирайтер",
    "написать текст", "статья на заказ", "перевод", "переводчик", "дизайн логотип", "логотип",
    "фирменный стиль", "видеомонтаж", "монтаж видео", "озвучка", "озвучить",
    "таргетолог", "таргетированная реклама", "настройка реклам", "сео продвижение", "сео оптимизация",
]


def _normalize_text(text: str) -> str:
    """Lowercase and collapse whitespace for matching."""
    if not text:
        return ""
    return " ".join(str(text).lower().split())


def _parse_budget(budget_str: str) -> float | None:
    """Parse budget string (e.g. '1 500 ₽', '5000 руб', '$20') to float. Returns None if unparseable."""
    if not budget_str or not isinstance(budget_str, str):
        return None
    # Remove currency symbols and spaces, keep digits and one comma/dot
    cleaned = re.sub(r"[^\d.,\s]", "", budget_str)
    cleaned = cleaned.replace(" ", "").replace(",", ".")
    # Take first number (e.g. "5000.50" or "5000")
    match = re.search(r"\d+\.?\d*", cleaned)
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def is_relevant(
    project: dict[str, Any],
    keywords: list[str] | None = None,
    stop_words: list[str] | None = None,
    min_budget: float = 1000.0,
) -> bool:
    """
    Return True if project passes pre-filter:
    - Contains at least one keyword (in title + description).
    - Contains no stop-word.
    - Budget (if present) >= min_budget.
    """
    keywords = keywords or DEFAULT_KEYWORDS
    stop_words = stop_words or DEFAULT_STOP_WORDS

    title = project.get("title") or ""
    description = project.get("description") or ""
    combined = _normalize_text(title + " " + description)

    for sw in stop_words:
        if _normalize_text(sw) in combined:
            return False

    budget_val = _parse_budget(project.get("budget") or "")
    if budget_val is not None and budget_val < min_budget:
        return False

    for kw in keywords:
        if kw and _normalize_text(kw) in combined:
            return True
    return False
