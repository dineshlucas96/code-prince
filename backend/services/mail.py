import html
import logging
import smtplib
from email.message import EmailMessage
from email.utils import formataddr

from .. import config

log = logging.getLogger("codeprince.mail")
outbox: list[dict] = []  # filled when MAIL_MAILER=memory (tests)


def send(to: str, subject: str, body_html: str, **extra) -> None:
    """Raises if the message cannot be sent."""
    if config.MAIL_MAILER == "memory":
        outbox.append({"to": to, "subject": subject, "html": body_html, **extra})
        return
    if config.MAIL_MAILER == "log":
        log.warning("MAIL (not sent, MAIL_MAILER=log) to=%s subject=%s\n%s", to, subject, body_html)
        return
    message = EmailMessage()
    message["From"] = formataddr((config.MAIL_FROM_NAME, config.MAIL_FROM_ADDRESS))
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body_html, subtype="html")
    smtp_class = smtplib.SMTP_SSL if config.MAIL_ENCRYPTION == "ssl" else smtplib.SMTP
    with smtp_class(config.MAIL_HOST, config.MAIL_PORT, timeout=20) as smtp:
        if config.MAIL_ENCRYPTION == "tls":
            smtp.starttls()
        if config.MAIL_USERNAME:
            smtp.login(config.MAIL_USERNAME, config.MAIL_PASSWORD)
        smtp.send_message(message)


def _wrap(content: str) -> str:
    return f'<div style="font-family:Arial,sans-serif;max-width:520px;color:#222">{content}</div>'


def send_account_created(user, password: str) -> bool:
    """Sends the login email; returns False (and logs) instead of raising when mail is down."""
    body = _wrap(f"""
  <h2>Welcome to {html.escape(config.APP_NAME)}</h2>
  <p>Hi {html.escape(user.name)}, your {user.role} account has been created.</p>
  <table cellpadding="6" style="background:#f4f4f5;border-radius:6px">
    <tr><td>Login (email)</td><td><b>{html.escape(user.email)}</b></td></tr>
    <tr><td>Temporary password</td><td><b style="font-family:monospace">{html.escape(password)}</b></td></tr>
  </table>
  <p><a href="{config.APP_URL}/login">Log in</a></p>
  <p>To set your own password, use <a href="{config.APP_URL}/forgot-password">Forgot password</a> on the login page.</p>""")
    try:
        send(user.email, f"Your {config.APP_NAME} account", body, password=password)
        return True
    except Exception as exc:  # any mail failure must not abort an import
        log.warning("Credential mail failed for %s: %s", user.email, exc)
        return False


def send_link(to: str, subject: str, intro: str, label: str, url: str, **extra) -> None:
    send(to, subject, _wrap(f'<p>{html.escape(intro)}</p><p><a href="{html.escape(url)}">{html.escape(label)}</a></p>'),
         url=url, **extra)
