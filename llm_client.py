"""
OpenRouter (StepFun Step 3.5 Flash free) client for generating cover letters.
"""
import logging
import os
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

OPENROUTER_BASE = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")
MODEL = os.getenv("OPENROUTER_MODEL", "stepfun/step-3.5-flash:free")

SYSTEM_PROMPT = (
    "You are an expert Senior Developer and freelancer. "
    "Write a highly personalized, concise, and professional cover letter in Russian "
    "for the following job description. Avoid robotic, generic greetings. "
    "Highlight relevant skills (Python, AI, Automation, Bots). "
    "Be persuasive but brief (max 3 short paragraphs). "
    "Do not include placeholders, output only the final text ready to be sent."
)


class AIGenerator:
    """Generates cover letter text via OpenRouter chat completions."""

    def __init__(self, api_key: str, model: str = MODEL) -> None:
        self._api_key = api_key
        self._model = model

    async def generate_cover_letter(self, project_title: str, project_description: str) -> Optional[str]:
        """
        Call OpenRouter chat completions and return the cover letter text, or None on failure.
        """
        user_content = f"Project title:\n{project_title}\n\nDescription:\n{project_description}"
        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0.7,
            "max_tokens": 1024,
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        try:
            proxy = (os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY") or "").strip() or None
            async with httpx.AsyncClient(timeout=60.0, proxy=proxy) as client:
                resp = await client.post(
                    f"{OPENROUTER_BASE}/chat/completions",
                    json=payload,
                    headers=headers,
                )
                resp.raise_for_status()
                data = resp.json()
        except httpx.HTTPStatusError as e:
            logger.warning("OpenRouter HTTP error %s: %s", e.response.status_code, e.response.text)
            return None
        except httpx.ConnectError as e:
            logger.warning(
                "OpenRouter: не удалось подключиться — %s. "
                "Проверьте интернет/firewall/при необходимости VPN или задайте HTTP(S)_PROXY.",
                e,
            )
            return None
        except Exception as e:
            logger.exception("OpenRouter request failed: %s", e)
            return None

        try:
            choices = data.get("choices")
            if not choices or not isinstance(choices, list):
                logger.warning("OpenRouter response missing choices: %s", data)
                return None
            content = choices[0].get("message", {}).get("content")
            if not content or not isinstance(content, str):
                logger.warning("OpenRouter response missing content: %s", data)
                return None
            return content.strip()
        except (IndexError, KeyError, TypeError) as e:
            logger.warning("OpenRouter response parse error: %s", e)
            return None
