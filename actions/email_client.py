import imaplib
import smtplib
import ssl
import email
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from services.secure_config import load_config


def _get_smtp_config() -> dict | None:
    cfg = load_config()
    smtp = cfg.get("smtp", {})
    if not smtp.get("host") or not smtp.get("email") or not smtp.get("password"):
        return None
    return smtp


def save_smtp_config(host: str, port: int, email: str, password: str):
    from services.secure_config import save_config
    cfg = load_config()
    cfg["smtp"] = {"host": host, "port": port, "email": email, "password": password}
    save_config(cfg)


def send_email(to: str, subject: str, body: str, cc: str = "") -> str:
    try:
        smtp_cfg = _get_smtp_config()
        if not smtp_cfg:
            return "ERROR: SMTP not configured. Please configure email settings first."

        host = smtp_cfg["host"]
        port = smtp_cfg["port"]
        user = smtp_cfg["email"]
        pwd = smtp_cfg["password"]

        msg = MIMEMultipart()
        msg["From"] = user
        msg["To"] = to
        msg["Subject"] = subject
        if cc:
            msg["Cc"] = cc
        msg.attach(MIMEText(body, "plain"))

        recipients = [to]
        if cc:
            recipients.append(cc)

        context = ssl.create_default_context()
        with smtplib.SMTP(host, port) as server:
            server.starttls(context=context)
            server.login(user, pwd)
            server.sendmail(user, recipients, msg.as_string())

        return f"Email sent successfully to {to}."

    except Exception as e:
        return f"ERROR sending email: {e}"


def handle_email(parameters: dict) -> str:
    action = parameters.get("action", "send")
    if action == "send":
        to = parameters.get("to", "")
        subject = parameters.get("subject", "")
        body = parameters.get("body", "")
        cc = parameters.get("cc", "")
        return send_email(to=to, subject=subject, body=body, cc=cc)
    elif action == "read":
        folder = parameters.get("folder", "INBOX")
        limit = int(parameters.get("limit", 5))
        return read_emails(folder=folder, limit=limit)
    return "ERROR: Unknown email action. Use 'send' or 'read'."


def read_emails(folder: str = "INBOX", limit: int = 5) -> str:
    try:
        smtp_cfg = _get_smtp_config()
        if not smtp_cfg:
            return "ERROR: SMTP not configured. Please configure email settings first."

        host = smtp_cfg["host"]
        user = smtp_cfg["email"]
        pwd = smtp_cfg["password"]

        imap_host = host
        if imap_host.startswith("smtp"):
            imap_host = "imap" + imap_host[4:]

        with imaplib.IMAP4_SSL(imap_host) as mail:
            mail.login(user, pwd)
            mail.select(folder)

            status, messages = mail.search(None, "ALL")
            if status != "OK" or not messages[0]:
                return f"No emails found in {folder}."

            msg_ids = messages[0].split()[-limit:]
            result_lines = []

            for mid in reversed(msg_ids):
                status, data = mail.fetch(mid, "(RFC822)")
                if status != "OK":
                    continue
                raw = email.message_from_bytes(data[0][1])
                subject = raw.get("Subject", "(no subject)")
                sender = raw.get("From", "(unknown)")
                date = raw.get("Date", "(unknown date)")
                result_lines.append(f"From: {sender} | Subject: {subject} | Date: {date}")

            if not result_lines:
                return f"No readable emails in {folder}."
            return f"Recent emails in {folder}:\n" + "\n".join(result_lines)

    except Exception as e:
        return f"ERROR reading emails: {e}"
