"""Разбор письма: кодировки, отсев автоответов, цитаты, подписи, телефон/имя/компания, тип."""
import email
import hashlib
import html
import re
from dataclasses import dataclass, field
from email import policy
from email.utils import getaddresses, parsedate_to_datetime

from .config import DEFAULT_KIND, DEFAULT_RULES

QUOTE_MARKS = re.compile(
    r"^(-{2,}\s*(Original Message|Исходное сообщение|Пересылаемое сообщение).*|"
    r"(On|Am)\s.+(wrote|schrieb):\s*|.*\d{4}.*(написал|написала|пишет)(\(а\))?:\s*)$", re.I)
SIGN_MARKS = re.compile(r"^(--\s*|С уважением.*|Best regards.*|Regards.*|Отправлено с .*|Sent from .*|"
                        r"С наилучшими.*)$", re.I)
PHONE = re.compile(r"(?<!\d)(?:\+7|8)[\s\-(]*\d{3}[\s\-)]*\d{3}[\s\-]*\d{2}[\s\-]*\d{2}(?!\d)")
COMPANY = re.compile(r"((?:ООО|АО|ЗАО|ПАО|ИП)\s*[«\"“][^»\"”\n]{2,40}[»\"”])|Компания:\s*(.+)", re.I)
NAME_IN_TEXT = re.compile(r"меня зовут\s+([А-ЯЁ][а-яё]+(?:\s[А-ЯЁ][а-яё]+)?)", re.I)


@dataclass
class Parsed:
    message_id: str
    subject: str = ""
    sender: str = ""
    sender_name: str = ""
    received: str = ""
    refs: list[str] = field(default_factory=list)
    skip_reason: str = ""
    text: str = ""            # без цитат и подписи
    signature: str = ""
    phone: str = ""
    name: str = ""
    company: str = ""
    kind: str = ""
    attachments: list[str] = field(default_factory=list)


def _ids(value: str | None) -> list[str]:
    return re.findall(r"<[^<>\s]+>", value or "")


def skip_reason(msg) -> str:
    auto = (msg.get("Auto-Submitted") or "").strip().lower()
    if auto and auto != "no":
        return f"автоответ (Auto-Submitted: {auto})"
    if msg.get("X-Autoreply") or msg.get("X-Autorespond"):
        return "автоответ (X-Autoreply)"
    prec = (msg.get("Precedence") or "").strip().lower()
    if prec in ("bulk", "junk", "list", "auto_reply"):
        return f"рассылка (Precedence: {prec})"
    if msg.get("List-Unsubscribe") or msg.get("List-Id"):
        return "рассылка (есть List-Unsubscribe)"
    return ""


def body_text(msg) -> str:
    part = msg.get_body(preferencelist=("plain", "html"))
    if part is None:
        return ""
    try:
        text = part.get_content()
    except (LookupError, UnicodeDecodeError):  # неизвестная или битая кодировка
        text = part.get_payload(decode=True).decode("utf-8", "replace")
    if part.get_content_type() == "text/html":
        text = html.unescape(re.sub(r"<(br|/p|/div)[^>]*>", "\n", text, flags=re.I))
        text = re.sub(r"<[^>]+>", "", text)
    return text.replace("\r\n", "\n").replace("\xa0", " ")


def split_text(text: str) -> tuple[str, str]:
    """Возвращает (свой текст, подпись). Цитаты и всё после них отбрасывается."""
    own, sign, in_sign = [], [], False
    for line in text.split("\n"):
        s = line.strip()
        if QUOTE_MARKS.match(s):
            break
        if s.startswith(">"):
            continue
        if not in_sign and SIGN_MARKS.match(s):
            in_sign = True
        (sign if in_sign else own).append(line)
    return "\n".join(own).strip(), "\n".join(sign).strip()


def classify(subject: str, text: str, rules: dict) -> str:
    hay = f"{subject}\n{text}".lower()
    for kind, words in rules.items():
        if any(w in hay for w in words):
            return kind
    return DEFAULT_KIND


def parse(raw: bytes, rules: dict | None = None) -> Parsed:
    msg = email.message_from_bytes(raw, policy=policy.default)
    mid = (msg.get("Message-ID") or "").strip() or "<sha-" + hashlib.sha1(raw).hexdigest()[:16] + ">"
    p = Parsed(message_id=mid, subject=str(msg.get("Subject") or "").strip())
    name, addr = (getaddresses([str(msg.get("From") or "")]) or [("", "")])[0]
    p.sender, p.sender_name = addr, name
    try:
        p.received = parsedate_to_datetime(msg["Date"]).strftime("%Y-%m-%d %H:%M")
    except (TypeError, ValueError):
        p.received = ""
    reply_to = _ids(msg.get("In-Reply-To"))
    p.refs = reply_to + [r for r in _ids(msg.get("References")) if r not in reply_to]
    p.skip_reason = skip_reason(msg)
    if p.skip_reason:
        return p
    p.attachments = [part.get_filename() for part in msg.iter_attachments() if part.get_filename()]
    p.text, p.signature = split_text(body_text(msg))
    full = p.text + "\n" + p.signature
    m = PHONE.search(full)
    if m:
        p.phone = "+7" + re.sub(r"\D", "", m.group())[-10:]
    m = COMPANY.search(full)
    if m:
        p.company = (m.group(1) or m.group(2)).strip()
    p.name = _name(p, full)
    p.kind = classify(p.subject, p.text, rules or DEFAULT_RULES)
    return p


def _name(p: Parsed, full: str) -> str:
    m = NAME_IN_TEXT.search(full)
    if m:
        return m.group(1)
    if p.sender_name:
        return p.sender_name
    lines = [l.strip() for l in p.signature.split("\n")[1:] if l.strip()]
    if lines and re.fullmatch(r"[А-ЯЁA-Z][а-яёa-z]+(\s[А-ЯЁA-Z][а-яёa-z]+){0,2}", lines[0]):
        return lines[0]
    return p.sender.split("@")[0]
