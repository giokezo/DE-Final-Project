from __future__ import annotations

import json
import logging
import urllib.request
from typing import Any

from chembl.config import settings

logger = logging.getLogger(__name__)

_ALERT_IMAGE_URL = "https://i.imgur.com/lhJ3e6i.png"
_ALERT_OWNER = "Giorgi Kezevadze"


def _failure_card(context: dict[str, Any]) -> dict[str, Any]:
    ti = context.get("task_instance")
    dag_id = getattr(ti, "dag_id", "unknown_dag")
    task_id = getattr(ti, "task_id", "unknown_task")
    when = context.get("logical_date") or context.get("execution_date")
    log_url = getattr(ti, "log_url", None)

    card: dict[str, Any] = {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": "1.4",
        "body": [
            {
                "type": "TextBlock",
                "text": "Airflow task failed",
                "weight": "Bolder",
                "size": "Large",
                "color": "Attention",
                "wrap": True,
            },
            {
                "type": "FactSet",
                "facts": [
                    {"title": "DAG", "value": str(dag_id)},
                    {"title": "Task", "value": str(task_id)},
                    {"title": "When", "value": str(when)},
                ],
            },
            {
                "type": "TextBlock",
                "text": f"alert by {_ALERT_OWNER}",
                "size": "Small",
                "isSubtle": True,
                "wrap": True,
            },
            {"type": "Image", "url": _ALERT_IMAGE_URL, "size": "Stretch", "altText": "task failed"},
        ],
    }
    if log_url:
        card["actions"] = [{"type": "Action.OpenUrl", "title": "View log", "url": str(log_url)}]

    return {
        "type": "message",
        "attachments": [
            {"contentType": "application/vnd.microsoft.card.adaptive", "content": card}
        ],
    }


def notify_failure(context: dict[str, Any]) -> None:
    message = _failure_card(context)
    webhook = settings.teams_webhook_url.strip()
    if not webhook:
        logger.warning("TEAMS_WEBHOOK_URL not set; failure notification not delivered")
        return

    payload = json.dumps(message).encode("utf-8")
    request = urllib.request.Request(
        webhook,
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        urllib.request.urlopen(request, timeout=10)
    except Exception:
        logger.exception("Failed to post Teams failure notification")
