"""Brevo-first email delivery: payload, fallback and failure behaviour.

No test sends a real email. The provider call is replaced, so what is checked
is what Intern-Net would send and how it treats the answer.
"""

from __future__ import annotations

import logging

import httpx
import pytest

from app import email_codes
from app.core.config import settings
from app.core.exceptions import APIError


def brevo_ok(calls: list[dict]):
    def fake_post(url, headers=None, json=None, timeout=None):
        calls.append({"url": url, "headers": headers, "body": json})
        return httpx.Response(201, json={"messageId": "test"})

    return fake_post


def test_brevo_is_tried_first_and_gets_the_expected_payload(monkeypatch):
    monkeypatch.setattr(settings, "brevo_api_key", "test-key-not-real")
    monkeypatch.setattr(settings, "mail_from", "no-reply@internnet.dev")
    calls: list[dict] = []
    monkeypatch.setattr(email_codes.httpx, "post", brevo_ok(calls))

    assert email_codes.deliver_email("student@example.com", "Subject", "Text", "<p>Text</p>") is True
    assert len(calls) == 1
    sent = calls[0]
    assert sent["url"] == settings.brevo_url
    assert sent["headers"]["api-key"] == "test-key-not-real"
    assert sent["body"]["sender"]["email"] == "no-reply@internnet.dev"
    assert sent["body"]["to"] == [{"email": "student@example.com"}]
    assert sent["body"]["subject"] == "Subject"
    assert sent["body"]["htmlContent"] == "<p>Text</p>"


def test_brevo_rejection_is_logged_without_the_key(monkeypatch, caplog):
    monkeypatch.setattr(settings, "brevo_api_key", "test-key-not-real")
    monkeypatch.setattr(settings, "smtp_user", "")
    monkeypatch.setattr(settings, "smtp_password", "")
    monkeypatch.setattr(settings, "environment", "development")

    def reject(url, headers=None, json=None, timeout=None):
        return httpx.Response(400, json={"code": "invalid_parameter", "message": "sender not verified"})

    monkeypatch.setattr(email_codes.httpx, "post", reject)

    with caplog.at_level(logging.WARNING):
        assert email_codes.deliver_email("student@example.com", "S", "T", "<p>T</p>") is False
    assert "sender not verified" in caplog.text
    assert "test-key-not-real" not in caplog.text


def test_production_fails_loudly_when_no_provider_accepts(monkeypatch):
    monkeypatch.setattr(settings, "brevo_api_key", "test-key-not-real")
    monkeypatch.setattr(settings, "smtp_user", "")
    monkeypatch.setattr(settings, "smtp_password", "")
    monkeypatch.setattr(settings, "environment", "production")
    monkeypatch.setattr(
        email_codes.httpx, "post", lambda *a, **k: httpx.Response(500, json={"message": "down"})
    )

    with pytest.raises(APIError) as error:
        email_codes.deliver_email("student@example.com", "S", "T", "<p>T</p>")
    assert error.value.code == "email_unavailable"
    assert error.value.status_code == 502


def test_brevo_network_failure_falls_back_to_development_behaviour(monkeypatch):
    monkeypatch.setattr(settings, "brevo_api_key", "test-key-not-real")
    monkeypatch.setattr(settings, "smtp_user", "")
    monkeypatch.setattr(settings, "smtp_password", "")
    monkeypatch.setattr(settings, "environment", "development")

    def down(*args, **kwargs):
        raise httpx.ConnectError("no route")

    monkeypatch.setattr(email_codes.httpx, "post", down)
    # Development returns False so the caller shows the code instead.
    assert email_codes.deliver_email("student@example.com", "S", "T", "<p>T</p>") is False


def test_smtp_is_used_when_brevo_is_not_configured(monkeypatch):
    monkeypatch.setattr(settings, "brevo_api_key", "")
    monkeypatch.setattr(settings, "smtp_user", "sender@example.com")
    monkeypatch.setattr(settings, "smtp_password", "app-password")
    used: list[str] = []
    monkeypatch.setattr(email_codes, "_send_via_smtp", lambda *a, **k: used.append("smtp"))

    assert email_codes.deliver_email("student@example.com", "S", "T", "<p>T</p>") is True
    assert used == ["smtp"]
