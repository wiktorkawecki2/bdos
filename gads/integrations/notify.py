"""Notify — powiadomienia Slack i email."""

import json
import smtplib
from email.mime.text import MIMEText
from typing import Any

import requests


def slack(webhook_url: str, text: str, channel: str | None = None) -> bool:
    """Wyślij wiadomość na Slack przez webhook."""
    payload: dict[str, Any] = {"text": text}
    if channel:
        payload["channel"] = channel

    try:
        resp = requests.post(webhook_url, json=payload, timeout=10)
        return resp.status_code == 200
    except Exception:
        return False


def email(smtp_host: str, smtp_port: int, username: str, password: str,
          to: str, subject: str, body: str,
          from_addr: str | None = None) -> bool:
    """Wyślij email przez SMTP."""
    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = from_addr or username
    msg["To"] = to

    try:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.starttls()
            server.login(username, password)
            server.send_message(msg)
        return True
    except Exception:
        return False
