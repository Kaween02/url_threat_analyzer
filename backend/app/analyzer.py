"""URL-only heuristic analyzer.

This is a prototype. It does not contact reputation providers and does not
fetch page content. A "Safe" result means no heuristic matched; it is not a
guarantee that the link is harmless.
"""

from urllib.parse import urlsplit
import ipaddress
import re

SUSPICIOUS_TOKENS = {
    "login",
    "signin",
    "verify",
    "verification",
    "account",
    "secure",
    "security",
    "update",
    "password",
    "wallet",
    "bank",
    "banking",
    "billing",
    "invoice",
    "support",
    "confirm",
    "unlock",
    "recover",
    "reset",
    "gift",
    "prize",
    "bonus",
}

SHORTENER_HOSTS = {
    "bit.ly",
    "goo.gl",
    "t.co",
    "tinyurl.com",
    "ow.ly",
    "is.gd",
    "buff.ly",
    "rebrand.ly",
    "cutt.ly",
    "shorturl.at",
    "rb.gy",
    "tiny.cc",
    "adf.ly",
    "bit.do",
}

SUSPICIOUS_TLDS = {
    "zip",
    "mov",
    "top",
    "xyz",
    "click",
    "link",
    "gq",
    "tk",
    "ml",
    "ga",
    "cf",
    "work",
    "review",
    "country",
    "kim",
    "party",
    "gdn",
    "stream",
    "download",
    "icu",
    "buzz",
    "cam",
    "rest",
    "monster",
    "quest",
    "cyou",
    "sbs",
}

BRANDS = {
    "paypal",
    "apple",
    "google",
    "microsoft",
    "amazon",
    "netflix",
    "facebook",
    "instagram",
    "whatsapp",
    "dropbox",
    "coinbase",
    "binance",
    "metamask",
}

MULTI_LEVEL_SUFFIXES = {
    "co.uk",
    "com.au",
    "co.jp",
    "co.in",
    "com.br",
    "co.nz",
    "co.za",
    "com.mx",
}

_TOKEN_SPLIT = re.compile(r"[^a-z0-9]+")


def _tokens(value: str) -> set[str]:
    return {token for token in _TOKEN_SPLIT.split(value.lower()) if token}


def _registered_domain(labels: list[str]) -> str:
    if len(labels) <= 2:
        return ".".join(labels)
    suffix = ".".join(labels[-2:])
    if suffix in MULTI_LEVEL_SUFFIXES and len(labels) >= 3:
        return ".".join(labels[-3:])
    return suffix


def _parse(value: str):
    try:
        parsed = urlsplit(value)
    except ValueError as exc:
        raise ValueError("Enter a valid HTTP or HTTPS URL.") from exc
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("Enter a valid HTTP or HTTPS URL.")
    return parsed


def analyze_url(raw: str) -> dict:
    value = raw.strip()
    if not value:
        raise ValueError("Enter a URL to analyze.")
    if any(character.isspace() for character in value):
        raise ValueError("The URL must not contain spaces.")
    if not value.lower().startswith(("http://", "https://")):
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", value):
            raise ValueError("Enter a valid HTTP or HTTPS URL.")
        value = "https://" + value

    parsed = _parse(value)
    host = (parsed.hostname or "").lower().rstrip(".")
    path = parsed.path or ""
    labels = [label for label in host.split(".") if label]

    indicators: list[str] = []
    score = 0

    def add(points: int, message: str) -> None:
        nonlocal score
        score += points
        indicators.append(message)

    if parsed.scheme == "http":
        add(15, "The link uses HTTP instead of encrypted HTTPS.")

    is_ip = False
    try:
        ipaddress.ip_address(host)
        is_ip = True
        add(30, "The hostname is a raw IP address rather than a regular domain.")
    except ValueError:
        pass

    if not is_ip and "." not in host:
        add(15, "The hostname is a single word with no domain ending; confirm the destination.")

    if len(value) > 120:
        add(10, "The URL is unusually long.")

    if host.count(".") >= 4:
        add(10, "The hostname has an unusually large number of subdomain levels.")

    if "@" in parsed.netloc:
        add(35, "The address contains an @ symbol that can hide the real destination.")

    if host.startswith("xn--") or ".xn--" in host:
        add(15, "The hostname uses internationalized/punycode labels; check the spelling carefully.")

    if any(ord(character) > 127 for character in host):
        add(15, "The hostname contains non-ASCII characters that can imitate a real domain.")

    if re.search(r"\d{5,}", host):
        add(10, "The hostname contains a long numeric sequence.")

    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Enter a valid HTTP or HTTPS URL.") from exc
    if port is not None and port not in {80, 443}:
        add(10, f"The link uses the non-standard port {port}.")

    if host in SHORTENER_HOSTS:
        add(25, "The link uses a URL shortener, so the real destination is hidden.")
    elif "." in host:
        registered = _registered_domain(labels)
        if registered in SHORTENER_HOSTS:
            add(25, "The link uses a URL shortener, so the real destination is hidden.")

    tld = labels[-1] if labels else ""
    if tld in SUSPICIOUS_TLDS:
        add(15, f"The domain ending .{tld} is often used in abuse campaigns.")

    if labels:
        registered = _registered_domain(labels)
        hyphens = registered.count("-")
        if hyphens >= 2:
            add(10, "The registered domain contains many hyphens, a common lure pattern.")
        registered_labels = registered.split(".")
        subdomain = ".".join(labels[: len(labels) - len(registered_labels)])
        subdomain_tokens = _tokens(subdomain)
        impersonated = sorted(
            brand
            for brand in BRANDS
            if brand not in _tokens(registered) and brand in subdomain_tokens
        )
        if impersonated:
            add(
                25,
                "A well-known brand name appears outside the registered domain: "
                + ", ".join(impersonated)
                + ".",
            )

    suspicious = sorted(SUSPICIOUS_TOKENS & (_tokens(host) | _tokens(path)))
    if suspicious:
        add(
            min(20, len(suspicious) * 5),
            "The address includes terms often used in account-verification lures: "
            + ", ".join(suspicious)
            + ".",
        )

    score = min(score, 100)

    if score >= 50:
        risk = "High Risk"
        explanation = (
            "Several warning signs were found. Avoid opening the link unless you "
            "can independently verify the destination."
        )
    elif score >= 25:
        risk = "Suspicious"
        explanation = (
            "Some warning signs were found. Verify the domain through an official "
            "source before continuing."
        )
    elif score >= 10:
        risk = "Low Risk"
        explanation = (
            "A small number of warning signs were found. Proceed carefully and "
            "check the destination."
        )
    else:
        risk = "Safe"
        explanation = (
            "No warning signs were detected by this basic URL-only check. This "
            "does not guarantee the website is safe."
        )
        indicators.append(
            "This prototype does not yet check live threat-intelligence feeds or page content."
        )

    if not indicators:
        indicators.append("No indicators matched the current prototype rules.")

    return {
        "normalized_url": value,
        "risk": risk,
        "score": score,
        "explanation": explanation,
        "indicators": indicators,
    }
