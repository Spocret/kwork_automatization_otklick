"""
Telegram notification sender (HTML format).
Sends a message on successful Kwork proposal submission.
"""
import html
import logging
from typing import Optional

import httpx

logger = logging.getLogger(__name__)


def _escape_html(text: str) -> str:
    """Escape &, <, > for use inside HTML body."""
    return html.escape(str(text), quote=False)


class Notifier:
    """Sends formatted notifications to Telegram via Bot API."""

    def __init__(self, bot_token: str, chat_id: str) -> None:
        self._bot_token = bot_token
        self._chat_id = chat_id
        self._base_url = f"https://api.telegram.org/bot{bot_token}"

    async def send_proposal_sent(
        self,
        project_title: str,
        budget: str,
        url: str,
        cover_letter_preview: str,
    ) -> bool:
        """
        Send "New Kwork Proposal Sent" message with project details and first 300 chars of cover letter.
        Returns True on success, False on failure (logs and continues).
        """
        title_esc = _escape_html(project_title)
        budget_esc = _escape_html(budget)
        url_esc = _escape_html(url)
        preview = _escape_html((cover_letter_preview or "")[:300])
        if len(cover_letter_preview or "") > 300:
            preview += "..."

        text = (
            "🚀 <b>New Kwork Proposal Sent!</b>\n\n"
            f"📁 <b>Project:</b> {title_esc}\n"
            f"💰 <b>Budget:</b> {budget_esc}\n"
            f"🔗 <b>Link:</b> <a href=\"{url_esc}\">{url_esc}</a>\n\n"
            "📝 <b>Cover Letter Generated:</b>\n"
            f"{preview}"
        )
        payload = {
            "chat_id": self._chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"{self._base_url}/sendMessage",
                    json=payload,
                )
                resp.raise_for_status()
                return True
        except httpx.HTTPStatusError as e:
            logger.warning(
                "Telegram send_proposal_sent failed %s: %s",
                e.response.status_code,
                e.response.text,
            )
            return False
        except Exception as e:
            logger.warning("Telegram notification failed: %s", e)
            return False

    async def send_project_found(
        self,
        project_title: str,
        budget: str,
        url: str,
        description_preview: str = "",
    ) -> bool:
        """
        Send "Found suitable project" notification (even if reply was not sent).
        """
        title_esc = _escape_html(project_title)
        budget_esc = _escape_html(budget)
        url_esc = _escape_html(url)
        desc_esc = _escape_html((description_preview or "")[:400])
        if (description_preview or "") and len(description_preview) > 400:
            desc_esc += "..."

        text = (
            "📌 <b>Подходящая вакансия на Kwork</b>\n\n"
            f"📁 <b>Проект:</b> {title_esc}\n"
            f"💰 <b>Бюджет:</b> {budget_esc}\n"
            f"🔗 <b>Ссылка:</b> <a href=\"{url_esc}\">{url_esc}</a>\n"
        )
        if desc_esc:
            text += f"\n📝 <b>Описание:</b>\n{desc_esc}"
        payload = {
            "chat_id": self._chat_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"{self._base_url}/sendMessage",
                    json=payload,
                )
                resp.raise_for_status()
                return True
        except httpx.HTTPStatusError as e:
            logger.warning(
                "Telegram send_project_found failed %s: %s",
                e.response.status_code,
                e.response.text,
            )
            return False
        except Exception as e:
            logger.warning("Telegram notification failed: %s", e)
            return False
