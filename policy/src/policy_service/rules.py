"""Pure functions: text in, decision out. No network, no clock, no database.

Three questions are answered here:

* ``read_enquiry``: is this a message we accept, what is it about, and what do we answer by default?
* ``draft_from_model``: what did the model write, and can we use it?
* ``check_draft``: may this exact text go out to this exact address?
"""

from __future__ import annotations

import json
import re
import tomllib
import unicodedata
from dataclasses import dataclass, field
from importlib import resources
from typing import Any, Literal

Author = Literal["model", "person"]

EMAIL = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63})+$")

URL = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
# Any word, a dot and letters: mail programs turn "evil.ru" into a link by themselves. It also catches a
# missing space after a full stop. That is fine: the template goes on and nobody clicks on a surprise.
BARE_DOMAIN = re.compile(r"\b[\w-]+(?:\.[\w-]+)*\.[^\W\d_]{2,24}\b")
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


def reply(name: str, paragraph: str, language: str, rules: dict[str, Any]) -> tuple[str, str]:
    """Put our greeting and our closing around one paragraph, whoever wrote it."""
    texts = rules["replies"][language]
    # The name comes from outside and ends up in our text: it gets the same treatment as a model's words.
    usable = name and not _forbidden_content(name, rules) and not INJECTION.search(name)
    greeting = texts["greeting"].replace("{name}", name) if usable else texts["greeting_without_name"]
    return texts["subject"], "\n\n".join([greeting, paragraph, texts["closing"]])


def model_request(message: str, language: str, rules: dict[str, Any]) -> dict[str, Any]:
    """The exact request for the model. It carries the message and nothing else about the customer."""
    model = rules["model"]
    instructions = model["instructions"].strip()
    instructions = instructions.replace("{business}", rules["business"]["name"])
    instructions = instructions.replace("{language_name}", rules["replies"][language]["language_name"])
    return {
        "model": model["name"],
        "stream": False,
        "system": instructions,
        "prompt": f"Customer message:\n<<<\n{message.replace('<<<', '').replace('>>>', '')}\n>>>",
        "format": {
            "type": "object",
            "properties": {"paragraph": {"type": "string"}},
            "required": ["paragraph"],
        },
        "options": {"temperature": model["temperature"], "num_predict": model["max_tokens"], "seed": 7},
    }


def draft_from_model(
    *, output: str, name: str, email: str, language: str, category: str, rules: dict[str, Any]
) -> tuple[str, str, list[str]]:
    """Read the model's answer as text from a stranger. Returns subject, body and why it cannot be used."""
    if not output.strip():
        return "", "", ["no_answer"]
    if category in rules["model"]["never_for"]:
        return "", "", ["delicate"]
    try:
        paragraph = json.loads(output)["paragraph"]
    except (ValueError, KeyError, TypeError):
        return "", "", ["unreadable"]
    if not isinstance(paragraph, str) or len(clean(paragraph)) < rules["limits"]["paragraph_min"]:
        return "", "", ["unreadable"]
    subject, body = reply(name, clean(paragraph), language, rules)
    return (
        subject,
        body,
        check_draft(author="model", enquiry_email=email, to=email, subject=subject, body=body, rules=rules),
    )


def read_enquiry(payload: dict[str, Any], rules: dict[str, Any]) -> Enquiry:
    # Anything can arrive here. What is not text counts as missing.
    given = {key: value for key, value in payload.items() if isinstance(value, str)}
    name = clean(given.get("name", ""), one_line=True)
    email = given.get("email", "").strip()
    message = clean(given.get("message", ""))
    language = given.get("language") if given.get("language") in rules["replies"] else "en"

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

    category = classify(message, rules)
    subject, body = reply(name, rules["replies"][language][category], language, rules)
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
    if any(c != "\n" and c != "\t" and unicodedata.category(c) in {"Cc", "Cf"} for c in body.replace("\r\n", "\n")):
        reasons.append("hidden_characters")
    if not body.strip() or len(body) > rules["limits"]["draft_max"]:
        reasons.append("length")
    if author == "model":
        reasons += _forbidden_content(f"{subject}\n{body}", rules)
    return reasons
