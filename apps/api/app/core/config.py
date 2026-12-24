import os


def get_github_token() -> str | None:
    """Return the optional server-side GitHub token."""
    return os.getenv("GITHUB_TOKEN") or None


def get_cors_origins() -> list[str]:
    """Read allowed browser origins from a comma-separated environment value."""
    value = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return [origin.strip() for origin in value.split(",") if origin.strip()]
