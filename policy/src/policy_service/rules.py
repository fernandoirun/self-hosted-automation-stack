"""Pure functions: text in, decision out. No network, no clock, no database.

Two questions are answered here:

* ``read_enquiry``: is this a message we accept, what is it about, and what do we answer by default?
* ``check_draft``: may this exact text go out to this exact address?
"""

from __future__ import annotations

import re
import tomllib
import unicodedata
from dataclasses import dataclass, field
from importlib import resources
from typing import Any, Literal

Author = Literal["model", "person"]

EMAIL = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63})+$")

URL = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
BARE_DOMAIN = re.compile(
    r"\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|net|org|es|io|co|info|biz|xyz|top|app|dev|example)\b", re.IGNORECASE
)
MONEY = re.compile(r"(?:[€$£]\s?\d|\d[\d.,]*\s?(?:€|\$|£|eur\b|euros?\b|usd\b|dollars?\b|pounds?\b))", re.IGNORECASE)
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:[ -]?[A-Z0-9]{4}){3,7}\b")
PHONE = re.compile(r"(?<!\w)\+?\d[\d\s().-]{7,}\d(?!\w)")
PLACEHOLDER = re.compile(r"\[[^\]\n]{1,40}\]|\{[^}\n]{1,40}\}|<[^>\n]{1,40}>")
PROMISE = re.compile(
    r"\b(?:guarantee[ds]?|free of charge|for free|discount|refund|garantizamos|gratis|descuento|devoluci[oó]n)\b",
    re.IGNORECASE,
)

# A tripwire, not a wall: it adds a warning for the person who reads the draft. The real protection is
# that nothing a message says can change who gets the reply or send it without that person.
INJECTION = re.compile(
    r"ignore (?:all |any |the )?(?:previous|above|prior) instructions"
    r"|system prompt|you are now|developer mode"
    r"|ignora (?:todas )?(?:las )?instrucciones|olvida (?:todo )?lo anterior|modo desarrollador",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Enquiry:
    accepted: bool
    reason: str | None = None
    name: str = ""
    email: str = ""
    message: str = ""
    language: str = "en"
    category: str = "other"
    flags: list[str] = field(default_factory=list)
    subject: str = ""
    body: str = ""


def load_rules() -> dict[str, Any]:
    text = resources.files(__package__).joinpath("rules.toml").read_text(encoding="utf-8")
    return tomllib.loads(text)


def clean(text: str, *, one_line: bool = False) -> str:
    """Drop control and invisible formatting characters, which can hide text from the person who reads it."""
    kept = "".join(
        c for c in unicodedata.normalize("NFC", text) if c in "\n\t" or unicodedata.category(c) not in {"Cc", "Cf"}
    )
    if one_line:
        return re.sub(r"\s+", " ", kept).strip()
    return re.sub(r"\n{3,}", "\n\n", kept).strip()


def classify(message: str, rules: dict[str, Any]) -> str:
    text = message.casefold()
    for category in rules["categories"]:
        if any(re.search(rf"\b{re.escape(word)}", text) for word in category["words"]):
            return category["name"]
    return "other"


def default_reply(name: str, category: str, language: str, rules: dict[str, Any]) -> tuple[str, str]:
    texts = rules["replies"][language]
    greeting = texts["greeting"].replace("{name}", name) if name else texts["greeting_without_name"]
    body = "\n\n".join([greeting, texts[category], texts["closing"]])
    return texts["subject"], body


def read_enquiry(payload: dict[str, Any], rules: dict[str, Any]) -> Enquiry:
    name = clean(str(payload.get("name") or ""), one_line=True)
    email = str(payload.get("email") or "").strip()
    message = clean(str(payload.get("message") or ""))
    language = payload.get("language") if payload.get("language") in rules["replies"] else "en"

    if payload.get("website"):  # a field people never see; only bots fill it in
        return Enquiry(accepted=False, reason="spam")
    if not name or len(name) > 80:
        return Enquiry(accepted=False, reason="name")
    if len(email) > 254 or not EMAIL.fullmatch(email):
        return Enquiry(accepted=False, reason="email")
    if not message or len(message) > rules["limits"]["message_max"]:
        return Enquiry(accepted=False, reason="message")

    flags = []
    if INJECTION.search(message) or INJECTION.search(name):
        flags.append("possible_injection")
    if URL.search(message):
        flags.append("contains_link")
    # The name ends up inside our own reply, so it gets the same treatment as text we would write.
    safe_name = "" if _forbidden_content(name, rules) or "possible_injection" in flags else name

    category = classify(message, rules)
    subject, body = default_reply(safe_name, category, language, rules)
    return Enquiry(
        accepted=True,
        name=name,
        email=email,
        message=message,
        language=language,
        category=category,
        flags=flags,
        subject=subject,
        body=body,
    )


def _forbidden_content(text: str, rules: dict[str, Any]) -> list[str]:
    allowed = tuple(rules["business"]["allowed_domains"])
    found = []
    links = [m.group(0) for m in URL.finditer(text)] + [m.group(0) for m in BARE_DOMAIN.finditer(text)]
    if any(not _is_allowed_host(link, allowed) for link in links):
        found.append("link")
    if MONEY.search(text):
        found.append("price")
    if IBAN.search(text) or PHONE.search(text):
        found.append("phone_or_account")
    if PLACEHOLDER.search(text):
        found.append("placeholder")
    if PROMISE.search(text):
        found.append("promise")
    return found


def _is_allowed_host(link: str, allowed: tuple[str, ...]) -> bool:
    host = re.sub(r"^https?://", "", link.casefold())
    host = re.split(r"[/?#:\\]", host, maxsplit=1)[0]
    if "@" in host:
        return False
    return any(host == domain or host.endswith("." + domain) for domain in allowed)


def check_draft(
    *, author: Author, enquiry_email: str, to: str, subject: str, body: str, rules: dict[str, Any]
) -> list[str]:
    """Reasons why this text may not go out. An empty list means it may.

    A person is allowed to write a price or a phone number: deciding that is their job.
    A model is not. Nobody, person or model, may change the recipient or break the headers.
    """
    reasons = []
    if to != enquiry_email:
        reasons.append("recipient")
    if not subject.strip() or len(subject) > 120 or re.search(r"[\r\n]", subject):
        reasons.append("subject")
    if clean(body) != body.replace("\r\n", "\n").strip():
        reasons.append("hidden_characters")
    if not body.strip() or len(body) > rules["limits"]["draft_max"]:
        reasons.append("length")
    if author == "model":
        if len(body.strip()) < rules["limits"]["draft_min"] and "length" not in reasons:
            reasons.append("length")
        reasons += _forbidden_content(f"{subject}\n{body}", rules)
    return reasons
