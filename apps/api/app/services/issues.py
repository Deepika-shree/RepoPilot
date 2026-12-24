import re
from typing import Any

from app.integrations.github import GitHubAPIError, GitHubClient

LABELS = {
    "good-first-issue": "good first issue",
    "help-wanted": "help wanted",
}
PAGE_SIZE = 20
MAX_SEARCH_RESULTS = 1000
_LANGUAGE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9+#. _-]{0,49}$")
_MARKDOWN_LINK_PATTERN = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
_HTML_TAG_PATTERN = re.compile(r"<[^>]+>")


class IssueFilterError(ValueError):
    """Raised when issue search filters are unsupported or malformed."""


def validate_issue_filters(labels: list[str] | None, language: str | None) -> tuple[list[str], str | None]:
    selected = list(dict.fromkeys(labels or []))
    if not selected:
        raise IssueFilterError("Select at least one beginner issue label.")

    invalid_labels = [label for label in selected if label not in LABELS]
    if invalid_labels:
        raise IssueFilterError("Choose good first issue, help wanted, or both.")

    normalized_language = language.strip() if language else None
    if normalized_language == "":
        normalized_language = None
    if normalized_language and not _LANGUAGE_PATTERN.fullmatch(normalized_language):
        raise IssueFilterError("Enter a language name using letters, numbers, spaces, +, #, dots, or hyphens (up to 50 characters).")

    return selected, normalized_language


def build_issue_query(labels: list[str], language: str | None) -> str:
    selected, normalized_language = validate_issue_filters(labels, language)
    label_values = ",".join(f'"{LABELS[label]}"' for label in selected)
    qualifiers = ["is:issue", "is:open", "is:public", f"label:{label_values}"]
    if normalized_language:
        qualifiers.append(f'language:"{normalized_language}"')
    return " ".join(qualifiers)


def _issue_excerpt(body: str | None, limit: int = 240) -> str:
    excerpt = _MARKDOWN_LINK_PATTERN.sub(r"\1", body or "")
    excerpt = _HTML_TAG_PATTERN.sub(" ", excerpt)
    excerpt = re.sub(r"[`*_~]+", "", excerpt)
    excerpt = " ".join(excerpt.split())
    if len(excerpt) > limit:
        return excerpt[: limit - 1].rstrip() + "…"
    return excerpt


def _repository_name(repository_url: str) -> str:
    parts = repository_url.rstrip("/").split("/")
    if len(parts) < 2:
        raise GitHubAPIError(502, "GitHub returned an issue without repository information.")
    return "/".join(parts[-2:])


def _shape_issue(item: dict[str, Any]) -> dict[str, Any]:
    try:
        labels = [label["name"] for label in item.get("labels", []) if isinstance(label, dict) and isinstance(label.get("name"), str)]
        return {
            "title": item["title"],
            "repository": _repository_name(item["repository_url"]),
            "number": item["number"],
            "labels": labels,
            "excerpt": _issue_excerpt(item.get("body")),
            "updated_at": item["updated_at"],
            "url": item["html_url"],
        }
    except (KeyError, TypeError) as error:
        raise GitHubAPIError(502, "GitHub returned incomplete issue details.") from error


async def search_beginner_issues(
    github_client: GitHubClient,
    labels: list[str] | None,
    language: str | None,
    page: int,
) -> dict[str, Any]:
    selected, normalized_language = validate_issue_filters(labels, language)
    if page < 1 or page > MAX_SEARCH_RESULTS // PAGE_SIZE:
        raise IssueFilterError("Page must be between 1 and 50.")

    response = await github_client.search_issues(
        build_issue_query(selected, normalized_language),
        page=page,
        per_page=PAGE_SIZE,
    )

    try:
        raw_items = response["items"]
        total_count = response["total_count"]
        if not isinstance(raw_items, list) or not isinstance(total_count, int):
            raise TypeError("GitHub returned an unexpected search response.")
        # GitHub search includes pull requests in issue search data; discard them explicitly.
        items = [_shape_issue(item) for item in raw_items if isinstance(item, dict) and "pull_request" not in item]
    except (KeyError, TypeError) as error:
        raise GitHubAPIError(502, "GitHub returned incomplete issue search results.") from error

    available_results = min(total_count, MAX_SEARCH_RESULTS)
    return {
        "items": items,
        "total_count": total_count,
        "page": page,
        "per_page": PAGE_SIZE,
        "has_more": page * PAGE_SIZE < available_results,
    }
