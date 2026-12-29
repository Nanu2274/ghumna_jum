import bcrypt


def hash_password(password: str) -> str:
    """Turn a plain password into a bcrypt hash for storage."""
    # bcrypt only looks at the first 72 bytes. The auth schemas limit input length.
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Return True when the plain password matches the stored hash."""
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"), password_hash.encode("utf-8")
        )
    except ValueError:
        # A malformed hash in the database must not crash the login page.
        return False
