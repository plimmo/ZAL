import os
import unittest
from unittest.mock import MagicMock, patch

from src.backend.email_service import send_account_recovery_email


class EmailServiceTests(unittest.TestCase):
    @patch.dict(
        os.environ,
        {
            "SMTP_HOST": "smtp.example.test",
            "SMTP_PORT": "587",
            "SMTP_USERNAME": "sender@example.test",
            "SMTP_PASSWORD": "app-password",
            "SMTP_FROM_EMAIL": "",
        },
        clear=False,
    )
    @patch("src.backend.email_service.smtplib.SMTP")
    def test_sends_recovery_email_over_starttls_using_sender_fallback(self, smtp_factory):
        smtp = MagicMock()
        smtp_factory.return_value.__enter__.return_value = smtp

        send_account_recovery_email("user@example.test", "+70000000001", "123456")

        smtp_factory.assert_called_once_with("smtp.example.test", 587, timeout=10)
        smtp.starttls.assert_called_once()
        smtp.login.assert_called_once_with("sender@example.test", "app-password")
        message = smtp.send_message.call_args.args[0]
        self.assertEqual(message["To"], "user@example.test")
        self.assertIn("+70000000001", message.get_content())
        self.assertIn("123456", message.get_content())

    @patch.dict(
        os.environ,
        {
            "SMTP_HOST": "smtp.example.test",
            "SMTP_USERNAME": "",
            "SMTP_PASSWORD": "",
            "SMTP_FROM_EMAIL": "",
        },
        clear=False,
    )
    def test_requires_smtp_credentials(self):
        with self.assertRaises(RuntimeError):
            send_account_recovery_email("user@example.test", "+70000000001", "123456")

    @patch.dict(
        os.environ,
        {
            "SMTP_HOST": "smtp.gmail.com",
            "SMTP_USERNAME": "sender@gmail.com",
            "SMTP_PASSWORD": "too-short",
            "SMTP_FROM_EMAIL": "sender@gmail.com",
        },
        clear=False,
    )
    @patch("src.backend.email_service.smtplib.SMTP")
    def test_rejects_non_app_password_for_gmail(self, smtp_factory):
        with self.assertRaisesRegex(RuntimeError, "16-символьный пароль приложения"):
            send_account_recovery_email("user@example.test", "+70000000001", "123456")
        smtp_factory.assert_not_called()


if __name__ == "__main__":
    unittest.main()
