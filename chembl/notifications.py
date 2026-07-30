from __future__ import annotations

import json
import logging
import urllib.request
from typing import Any

from chembl.config import settings

logger = logging.getLogger(__name__)


def _format_failure(context: dict[str, Any]) -> str:
    ti = context.get("task_instance")
    dag_id = getattr(ti, "dag_id", "unknown_dag")
    task_id = getattr(ti, "task_id", "unknown_task")
    execution_date = context.get("logical_date") or context.get("execution_date")
    return f":red_circle: Airflow failure — {dag_id}.{task_id} @ {execution_date}"


def notify_failure(context: dict[str, Any]) -> None:
    message = _format_failure(context)
    webhook = settings.slack_webhook_url.strip()
    if not webhook:
        logger.warning("SLACK_WEBHOOK_URL not set; failure not delivered: %s", message)
        return

    payload = json.dumps({"text": message}).encode("utf-8")
    request = urllib.request.Request(
        webhook,
        data=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        urllib.request.urlopen(request, timeout=10)
    except Exception:
        logger.exception("Failed to post Slack failure notification")
