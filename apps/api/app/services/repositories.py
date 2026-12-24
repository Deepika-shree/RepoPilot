import re
from typing import Any
from urllib.parse import urlsplit

from app.integrations.github import GitHubAPIError, GitHubClient

_REPOSITORY_PART = re.compile(r"^[A-Za-z0-9_.-]+$")


class RepositoryUrlError(ValueError):
    """Raised when a value is not a public GitHub repository URL."""


def parse_repository_url(value: str) -> tuple[str, str]:
    """Extract owner and repository from an HTTPS github.com repository URL."""
    try:
        parsed = urlsplit(value.strip())
        hostname = parsed.hostname
        has_port = parsed.port is not None
    except ValueError as error:
        raise RepositoryUrlError("Enter a valid public GitHub repository URL.") from error

    match = re.fullmatch(r"/([^/]+)/([^/]+)/?", parsed.path)
    if (
        parsed.scheme.lower() != "https"
        or hostname is None
        or hostname.lower() not in {"github.com", "www.github.com"}
        or has_port
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or match is None
        or not all(_REPOSITORY_PART.fullmatch(part) for part in match.groups())
    ):
        raise RepositoryUrlError("Enter a repository URL in the format https://github.com/owner/repository.")

    owner, repository = match.groups()
    if repository.lower().endswith(".git"):
        repository = repository[:-4]
    if not owner or not repository:
        raise RepositoryUrlError("Enter a repository URL in the format https://github.com/owner/repository.")

    return owner, repository


async def analyze_repository(url: str, github_client: GitHubClient) -> dict[str, Any]:
    owner, repository = parse_repository_url(url)
    data = await github_client.get_repository(owner, repository)

    try:
        details = {
            "name": data["name"],
            "owner": data["owner"]["login"],
            "description": data.get("description"),
            "language": data.get("language"),
            "stars": data["stargazers_count"],
            "forks": data["forks_count"],
            "open_issues": data["open_issues_count"],
            "created_at": data["created_at"],
            "url": data["html_url"],
        }
        if not isinstance(details["name"], str) or not isinstance(details["owner"], str):
            raise TypeError("Repository name or owner was missing.")
    except (KeyError, TypeError) as error:
        raise GitHubAPIError(502, "GitHub returned incomplete repository details.") from error

    return details
