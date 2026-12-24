"""One Twilio number and the one phone it may text. This application sends every text itself.

Logistics sends none. Its own SMS is switched off, and it never sees a number or a credential.
"""

import base64
import hmac
import os
import re
from collections.abc import Mapping
from typing import Any
from urllib.parse import parse_qsl, urlsplit
from uuid import UUID

import httpx
from starlette.requests import Request

INBOUND = "/hooks/twilio/inbound"
STATUS = "/hooks/twilio/status/"
HOSTS = {"ie1": "https://api.dublin.ie1.twilio.com", "us1": "https://api.twilio.com"}
# The words phone networks treat as an opt-out. Logistics checks the same list for its simulator.
OPT_OUT = {"STOP", "STOPALL", "UNSUBSCRIBE", "CANCEL", "END", "QUIT", "REVOKE", "OPTOUT", "OPT OUT"}
CUSTOMERS = {
    "alex": UUID("20000000-0000-4000-8000-000000000001"),
    "sam": UUID("20000000-0000-4000-8000-000000000002"),
}
RESULTS = {
    **dict.fromkeys(("accepted", "scheduled", "queued", "sending"), "queued"),
    "sent": "sent",
    **dict.fromkeys(("delivered", "read"), "delivered"),
    **dict.fromkeys(("undelivered", "failed", "canceled"), "failed"),
}
SYNTHETIC = "AC" + "0" * 32
GSM = set(
    "@£$¥èéùìòÇ\nØø\rÅåΔ_ΦΓΛΩΠΨΣΘΞÆæßÉ !\"#¤%&'()*+,-./0123456789:;<=>?¡ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    "ÄÖÑÜ§¿abcdefghijklmnopqrstuvwxyzäöñüà"
)
EXTENDED = set("^{}\\[~]|€")


class Rejected(Exception):
    """A callback that isn't Twilio's, or isn't about this phone."""

    def __init__(self, status: int):
        self.status = status


def segments(body: str) -> int:
    """What the text costs. One character outside the GSM alphabet more than halves each segment."""
    if all(c in GSM or c in EXTENDED for c in body):
        size, single, joined = len(body) + sum(c in EXTENDED for c in body), 160, 153
    else:
        size, single, joined = len(body.encode("utf-16-le")) // 2, 70, 67
    return 1 if size <= single else -(-size // joined)


class Phone:
    def __init__(self, env: Mapping[str, str]):
        def need(key: str, pattern: str) -> str:
            value = env.get(key, "")
            if not re.fullmatch(pattern, value):
                raise ValueError(f"Missing or invalid {key}")
            return value

        self.account = need("TWILIO_ACCOUNT_SID", "AC[0-9a-fA-F]{32}")
        self.secret = need("TWILIO_AUTH_TOKEN", "[0-9a-fA-F]{32}")
        self.key = (
            need("TWILIO_API_KEY_SID", "SK[0-9a-fA-F]{32}"),
            need("TWILIO_API_KEY_SECRET", "[A-Za-z0-9]{32}"),
        )
        self.number = need("TWILIO_FROM_NUMBER", r"\+44[1-9][0-9]{9}")
        self.to = need("LIVE_SMS_ALLOWLIST", r"\+[1-9][0-9]{7,14}")
        if self.number == self.to:
            raise ValueError("The two phone numbers must differ")
        self.customer = CUSTOMERS[need("TWILIO_CUSTOMER", "|".join(CUSTOMERS))]
        origin = urlsplit(env.get("TWILIO_PUBLIC_ORIGIN", ""))
        if (
            origin.scheme != "https"
            or not origin.hostname
            or origin.hostname in ("localhost", "127.0.0.1")
            or origin.username
            or origin.path not in ("", "/")
            or origin.query
            or origin.fragment
        ):
            raise ValueError("Set TWILIO_PUBLIC_ORIGIN to a public HTTPS origin")
        self.origin = f"https://{origin.netloc}"
        self.api = HOSTS[need("TWILIO_REGION", "|".join(HOSTS))]
        # Tests answer for Twilio themselves. Real credentials can never be pointed elsewhere.
        double = env.get("TWILIO_TEST_DOUBLE", "")
        if double:
            if self.account != SYNTHETIC:
                raise ValueError("A test double needs the synthetic account")
            self.api = double
        live = need("LIVE_SMS_ENABLED", "true|false") == "true"
        self.limit = int(need("SMS_DAILY_SEGMENT_LIMIT", "[1-9][0-9]?|100"))
        checks = ("CI", "GITHUB_ACTIONS", "OTTERPOST_E2E", "OTTERPOST_REPLAY")
        if live and not double and any(env.get(k, "") not in ("", "0", "false") for k in checks):
            raise ValueError("Automated runs can't send real texts")
        self.mode = "live" if live else "disabled"
        self.masked = "•••• " + self.to[-4:]
        # Consent belongs to this exact pairing. Changing any part of it needs a fresh agreement.
        pairing = f"{self.account}|{self.number}|{self.to}|{self.customer}"
        self.enrolment = hmac.digest(self.secret.encode(), pairing.encode(), "sha256").hex()

    def signature(self, path: str, fields: Mapping[str, str]) -> str:
        message = self.origin + path + "".join(k + v for k, v in sorted(fields.items()))
        return base64.b64encode(
            hmac.digest(self.secret.encode(), message.encode(), "sha1")
        ).decode()

    async def verify(self, request: Request) -> dict[str, str]:
        """Check a callback against the configured address, never against its own host headers."""
        path = request.url.path
        signed = request.headers.getlist("x-twilio-signature")
        if request.url.query or len(signed) != 1:
            raise Rejected(403)
        raw = await request.body()
        kind = request.headers.get("content-type", "").partition(";")[0].strip().lower()
        if kind != "application/x-www-form-urlencoded" or len(raw) > 32_768:
            raise Rejected(400)
        try:
            pairs = parse_qsl(raw.decode(), keep_blank_values=True, errors="strict")
        except UnicodeDecodeError:
            raise Rejected(400) from None
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise Rejected(400)
        if not hmac.compare_digest(self.signature(path, fields).encode(), signed[0].encode()):
            raise Rejected(403)
        ours = (
            fields.get("To") == self.number
            if path == INBOUND
            else fields.get("From") == self.number and fields.get("To") == self.to
        )
        if fields.get("AccountSid") != self.account or not ours:
            raise Rejected(403)
        if not is_sid(fields.get("MessageSid")):
            raise Rejected(422)
        return fields

    async def submit(self, http: httpx.AsyncClient, key: UUID, body: str) -> tuple[str, str | None]:
        """Try once. An unknown outcome stays unknown, because a second try could text twice."""
        try:
            response = await http.post(
                f"{self.api}/2010-04-01/Accounts/{self.account}/Messages.json",
                auth=self.key,
                data={
                    "From": self.number,
                    "To": self.to,
                    "Body": body,
                    "StatusCallback": f"{self.origin}{STATUS}{key}",
                },
            )
            if not response.is_success:
                refused = 400 <= response.status_code < 500 and response.status_code != 408
                return ("failed" if refused else "uncertain"), None
            result = response.json()
            sid = result.get("sid")
            if not is_sid(sid):
                return "uncertain", None
            return RESULTS.get(str(result.get("status")), "uncertain"), sid
        except httpx.HTTPError, ValueError, AttributeError:
            return "uncertain", None


def is_sid(value: Any) -> bool:
    return isinstance(value, str) and bool(re.fullmatch("SM[0-9a-fA-F]{32}", value))


def from_environment() -> Phone | None:
    """No provider means the simulated phone."""
    provider = os.getenv("SMS_PROVIDER", "simulated")
    if provider == "simulated" and os.getenv("LIVE_SMS_ENABLED", "false") == "false":
        return None
    if provider != "twilio":
        raise ValueError("Invalid SMS provider or live setting")
    return Phone(os.environ)


def present(p: dict[str, Any], phone: Phone | None, stopped: bool, customer: Any) -> None:
    """Describe the phone this application texts in place of Logistics' own SMS fields."""
    if not phone:
        # Two systems must never text the same person. A Logistics with a carrier is ignored.
        if p["sms_mode"] != "simulated":
            p["sms_mode"] = "disabled"
        p["phone"] = "simulated"
        return
    mine = UUID(str(customer)) == phone.customer
    p.update(
        phone=phone.enrolment if mine else "none",
        sms_mode=phone.mode if mine else "disabled",
        sms_contact=phone.masked if mine else None,
        sms_opted_out=stopped if mine else p["sms_opted_out"],
        sms_clarification=False,
        can_release_sms=False,
        can_request_delay=False,
    )
