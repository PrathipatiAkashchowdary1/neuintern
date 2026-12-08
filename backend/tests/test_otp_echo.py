"""Sign-up codes are only echoed back to the caller in development."""

import pytest

from app.core.config import settings


def _send(client, email):
    return client.post(
        "/api/auth/send-otp",
        json={"email": email, "purpose": "register"},
        headers={"X-Requested-With": "XMLHttpRequest"},
    )


def test_dev_without_smtp_echoes_code(client, monkeypatch):
    monkeypatch.setattr(settings, "environment", "development")
    res = _send(client, "dev-echo@example.com")
    assert res.status_code == 200
    assert "devOtp" in res.json()


def test_production_never_echoes_code(client, monkeypatch):
    monkeypatch.setattr(settings, "environment", "production")
    res = _send(client, "prod-echo@example.com")
    assert res.status_code == 200
    assert "devOtp" not in res.json()
