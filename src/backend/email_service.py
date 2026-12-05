import os
import smtplib
import ssl
from email.message import EmailMessage


def send_account_recovery_email(recipient: str, login: str, code: str) -> None:
    host = os.getenv("SMTP_HOST", "smtp.gmail.com").strip()
    username = os.getenv("SMTP_USERNAME", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").replace(" ", "")
    sender = os.getenv("SMTP_FROM_EMAIL", "").strip() or username

    if not host or not username or not password or not sender:
        raise RuntimeError("Настройте SMTP_HOST, SMTP_USERNAME, SMTP_PASSWORD и SMTP_FROM_EMAIL")
    if host.lower() == "smtp.gmail.com" and len(password) != 16:
        raise RuntimeError(
            "Для Gmail в SMTP_PASSWORD укажите 16-символьный пароль приложения Google."
        )

    try:
        port = int(os.getenv("SMTP_PORT", "587"))
    except ValueError as ex:
        raise RuntimeError("SMTP_PORT должен быть числом") from ex

    message = EmailMessage()
    message["Subject"] = "Восстановление аккаунта ZAL"
    message["From"] = sender
    message["To"] = recipient
    message.set_content(
        f"Ваш логин для входа в ZAL: {login}\n"
        f"Код для сброса пароля: {code}\n"
        "Код действует 10 минут и может быть использован только один раз. "
        "Если вы не запрашивали восстановление, проигнорируйте это письмо."
    )

    context = ssl.create_default_context()
    with smtplib.SMTP(host, port, timeout=10) as server:
        server.starttls(context=context)
        server.login(username, password)
        server.send_message(message)
