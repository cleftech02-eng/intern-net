"""Send one real test email through the configured transport.

This is a delivery check, not a unit test: it calls the provider and prints
what happened. It never prints a credential.

Usage:
    python -m scripts.send_test_email you@example.com
"""

from __future__ import annotations

import sys

from app.core.config import settings
from app.core.exceptions import APIError
from app.email_codes import deliver_email

SUBJECT = "Intern-Net delivery test"
TEXT = "This is a test email from the Intern-Net backend. If you can read it, delivery works."
HTML = "<p>This is a test email from the Intern-Net backend.</p><p>If you can read it, delivery works.</p>"


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python -m scripts.send_test_email you@example.com")
        return 2

    to = sys.argv[1].strip()
    print(f"environment: {settings.environment}")
    print(f"transport: {settings.active_mail_transport}")
    print(f"from address: {settings.smtp_from or settings.mail_from}")

    try:
        delivered = deliver_email(to, SUBJECT, TEXT, HTML)
    except APIError as exc:
        print(f"FAILED: {exc.code} - {exc.message}")
        return 1

    if delivered:
        print(f"ACCEPTED by {settings.active_mail_transport}: check the inbox and the spam folder.")
        return 0
    print("NOT SENT: no provider is configured, so development returns codes in the API instead.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
