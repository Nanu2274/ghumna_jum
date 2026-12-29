from pydantic import ValidationError


def first_error_message(error: ValidationError) -> str:
    """Take the first Pydantic error and make it readable for a form."""
    message = error.errors()[0]["msg"]
    return message.removeprefix("Value error, ")


def blank_to_none(value: str | None) -> str | None:
    """HTML forms send empty text for empty fields. Treat it as missing."""
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def with_query(url: str, query: str) -> str:
    """Add a query string to a URL that may already have one."""
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}{query}"


def safe_next_url(value: str | None) -> str:
    """Allow only local paths as a redirect target.

    This blocks open redirects such as "/login?next=https://evil.example".
    """
    if not value or not value.startswith("/") or value.startswith("//"):
        return "/"
    return value
