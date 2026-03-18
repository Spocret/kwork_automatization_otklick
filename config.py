"""
Configuration loader for Kwork automation.
Loads .env via python-dotenv and exposes constants and filter lists.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root (directory containing this file)
load_dotenv(Path(__file__).resolve().parent / ".env")

# --- Required env vars (validated at startup via validate_config()) ---
OPENROUTER_API_KEY = (os.getenv("OPENROUTER_API_KEY") or "").strip()
TELEGRAM_BOT_TOKEN = (os.getenv("TELEGRAM_BOT_TOKEN") or "").strip()
TELEGRAM_CHAT_ID = (os.getenv("TELEGRAM_CHAT_ID") or "").strip()

# --- Optional paths (defaults) ---
PROJECT_ROOT = Path(__file__).resolve().parent
COOKIES_PATH = os.getenv("COOKIES_PATH", str(PROJECT_ROOT / "cookies.json"))
DB_PATH = os.getenv("DB_PATH", str(PROJECT_ROOT / "kwork_orders.db"))

# --- Filtering ---
MIN_BUDGET = float(os.getenv("MIN_BUDGET", "1000"))

# A/B/C/E: заказы под Cursor (хотя бы одно ключевое слово)
KEYWORDS = [
    "python", "питон", "скрипт", "автоматизация", "парсер", "парсинг",
    "бот", "telegram", "телеграм", "верстка", "вёрстка", "верстка сайт",
    "фронтенд", "frontend", "html", "css", "javascript", "api",
    "django", "fastapi", "flask", "ai", "нейросет", "chatgpt", "openai",
    "llm", "чат-бот", "чат бот", "интеграция",
]

# Не твой профиль — отбрасываем
STOP_WORDS = [
    "студенческая работа", "курсовая", "диплом", "реферат", "копирайтинг", "копирайтер",
    "написать текст", "статья на заказ", "перевод", "переводчик", "перевод текст",
    "дизайн логотип", "логотип", "фирменный стиль", "видеомонтаж", "монтаж видео",
    "озвучка", "озвучить", "таргетолог", "таргетированная реклама", "настройка реклам",
    "сео продвижение", "сео оптимизация",
]

# --- Kwork ---
KWORK_PROJECTS_URL = "https://kwork.ru/projects"

# --- Режим: только уведомления в TG (True = ещё и автоподбор/отправка откликов)
ENABLE_AUTO_REPLY = os.getenv("ENABLE_AUTO_REPLY", "false").lower() in ("true", "1", "yes")

# --- Polling ---
POLL_INTERVAL_SEC = int(os.getenv("POLL_INTERVAL_SEC", "300"))


def validate_config() -> None:
    """Raise ValueError if required env vars are missing or still placeholders."""
    missing = []
    if not OPENROUTER_API_KEY or "your_openrouter" in OPENROUTER_API_KEY.lower():
        missing.append("OPENROUTER_API_KEY")
    if not TELEGRAM_BOT_TOKEN or "your_telegram" in TELEGRAM_BOT_TOKEN.lower():
        missing.append("TELEGRAM_BOT_TOKEN")
    if not TELEGRAM_CHAT_ID or "your_telegram" in TELEGRAM_CHAT_ID.lower():
        missing.append("TELEGRAM_CHAT_ID")
    if missing:
        raise ValueError(
            f"Missing or placeholder env vars: {', '.join(missing)}. "
            "Copy .env.example to .env and fill in values."
        )
