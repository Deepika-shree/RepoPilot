import re
from typing import Any
from urllib.parse import urlsplit

from app.integrations.github import GitHubAPIError, GitHubClient
from app.services.repositories import RepositoryUrlError, parse_repository_url

_ISSUE_PATH = re.compile(r"^/([^/]+)/([^/]+)/issues/([1-9][0-9]*)/?$")
_PULL_REQUEST_PATH = re.compile(r"^/([^/]+)/([^/]+)/(?:pull|pulls)/([1-9][0-9]*)/?$", re.IGNORECASE)


class IssueSelectionError(ValueError):
    """Raised when issue selection inputs are invalid or ambiguous."""


class PullRequestUrlError(IssueSelectionError):
    """Raised when a pull request is supplied where an issue is required."""


class PrivateRepositoryError(Exception):
    """Raised when a public issue cannot be prepared from a private repository."""


def parse_issue_url(value: str) -> tuple[str, str, int]:
    try:
        parsed = urlsplit(value.strip())
        hostname = parsed.hostname
        has_port = parsed.port is not None
    except ValueError as error:
        raise IssueSelectionError("Enter a valid public GitHub issue URL.") from error

    if (
        parsed.scheme.lower() != "https"
        or hostname is None
        or hostname.lower() not in {"github.com", "www.github.com"}
        or has_port
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise IssueSelectionError("Enter an issue URL in the format https://github.com/owner/repository/issues/123.")

    if _PULL_REQUEST_PATH.fullmatch(parsed.path):
        raise PullRequestUrlError("That URL is a pull request. Enter a GitHub issue URL instead.")
    match = _ISSUE_PATH.fullmatch(parsed.path)
    if match is None:
        raise IssueSelectionError("Enter an issue URL in the format https://github.com/owner/repository/issues/123.")

    owner, repository, issue_number = match.groups()
    return owner, repository, int(issue_number)


def _issue_labels(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [label["name"] for label in value if isinstance(label, dict) and isinstance(label.get("name"), str)]


def generate_pull_request_description(issue: dict[str, Any]) -> str:
    number = issue["number"]
    title = issue["title"]
    issue_url = issue["url"]
    return "\n".join(
        [
            "## Summary",
            f"[Describe the change you made for issue #{number}: {title}]",
            "",
            "## Related issue",
            f"#{number} — {issue_url}",
            "",
            "## Problem being addressed",
            f"[Describe the problem from issue #{number} that your changes address.]",
            "",
            "## Proposed solution",
            "[Explain how your changes address the problem.]",
            "",
            "## Implementation details",
            "[Describe the implementation details of your changes.]",
            "",
            "## Testing performed",
            "[List only the tests you actually ran, or state that testing was not performed.]",
            "",
            "## Screenshots (optional)",
            "[Add screenshots if useful, or remove this section.]",
            "",
            "## Additional notes (optional)",
            "[Add relevant notes, or remove this section.]",
        ]
    )


async def prepare_pull_request(
    github_client: GitHubClient,
    issue_url: str | None = None,
    repository_url: str | None = None,
    issue_number: int | None = None,
) -> dict[str, Any]:
    has_issue_url = bool(issue_url and issue_url.strip())
    has_repository_input = bool(repository_url and repository_url.strip()) or issue_number is not None

    if has_issue_url and has_repository_input:
        raise IssueSelectionError("Provide either an issue URL or a repository URL with an issue number, not both.")
    if has_issue_url:
        owner, repository, selected_number = parse_issue_url(issue_url or "")
    elif repository_url and issue_number is not None:
        if issue_number < 1:
            raise IssueSelectionError("Issue number must be a positive integer.")
        try:
            owner, repository = parse_repository_url(repository_url)
        except RepositoryUrlError as error:
            raise IssueSelectionError(str(error)) from error
        selected_number = issue_number
    else:
        raise IssueSelectionError("Provide an issue URL, or provide both a repository URL and issue number.")

    repository_data = await github_client.get_repository(owner, repository)
    if repository_data.get("private") is True:
        raise PrivateRepositoryError("Pull request preparation is available for public repositories only.")

    try:
        issue_data = await github_client.get_issue(owner, repository, selected_number)
    except GitHubAPIError as error:
        if error.status_code == 404:
            raise GitHubAPIError(404, f"Issue #{selected_number} was not found in {owner}/{repository}.") from error
        raise

    if "pull_request" in issue_data:
        raise PullRequestUrlError("That item is a pull request, not an issue. Select a GitHub issue instead.")

    try:
        issue = {
            "title": issue_data["title"],
            "number": issue_data["number"],
            "repository": f"{owner}/{repository_data.get('name', repository)}",
            "description": issue_data.get("body") or "",
            "labels": _issue_labels(issue_data.get("labels")),
            "url": issue_data["html_url"],
        }
        if not isinstance(issue["title"], str) or not isinstance(issue["description"], str):
            raise TypeError("Issue details were incomplete.")
    except (KeyError, TypeError) as error:
        raise GitHubAPIError(502, "GitHub returned incomplete issue details.") from error

    return {"issue": issue, "draft_description": generate_pull_request_description(issue)}
