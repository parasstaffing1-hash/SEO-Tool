from urllib.parse import urlsplit


class InvalidDomainError(ValueError):
    pass


def normalize_domain(value: str) -> str:
    value = value.strip()

    if not value:
        raise InvalidDomainError("A domain is required.")

    parsed = urlsplit(value if "://" in value else f"//{value}")

    if not parsed.hostname:
        raise InvalidDomainError("Use a host only, such as example.com.")

    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise InvalidDomainError("Do not include paths or query strings.")

    try:
        if parsed.port is not None:
            raise InvalidDomainError("Ports are not allowed.")
    except ValueError as error:
        raise InvalidDomainError("Invalid domain port.") from error

    return parsed.hostname.rstrip(".").casefold()
