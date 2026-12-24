import asyncio

import httpx
import pytest

from app.api.dependencies import get_github_client
from app.integrations.github import GitHubClient
from app.main import app
from app.services.pull_request_prep import (
    IssueSelectionError,
    PrivateRepositoryError,
    PullRequestUrlError,
    generate_pull_request_description,
    parse_issue_url,
    prepare_pull_request,
)

ISSUE_PAYLOAD = {
    "title": "Improve command-line error output",
    "number": 73,
    "body": "Users need a clearer message when configuration is missing.",
    "labels": [{"name": "good first issue"}, {"name": "cli"}],
    "html_url": "https://github.com/example/project/issues/73",
}


def client_for(issue_response: httpx.Response | None, private: bool = False) -> GitHubClient:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/repos/example/project":
            return httpx.Response(
                200,
                json={"name": "project", "private": private, "html_url": "https://github.com/example/project"},
            )
        if request.url.path == "/repos/example/project/issues/73":
            return issue_response or httpx.Response(404, json={"message": "Not Found"})
        raise AssertionError(f"Unexpected GitHub request: {request.url}")

    return GitHubClient(transport=httpx.MockTransport(handler))


def request_api(path: str, params: dict[str, str], github_client: GitHubClient) -> httpx.Response:
    app.dependency_overrides[get_github_client] = lambda: github_client

    async def send_request() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.get(path, params=params)

    try:
        return asyncio.run(send_request())
    finally:
        app.dependency_overrides.clear()


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://github.com/example/project/issues/73", ("example", "project", 73)),
        ("https://www.github.com/example/project/issues/73/", ("example", "project", 73)),
    ],
)
def test_issue_url_validation_accepts_public_issue_urls(url, expected):
    assert parse_issue_url(url) == expected


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/example/project",
        "https://github.com/example/project/issues/not-a-number",
        "http://github.com/example/project/issues/73",
        "https://evil.example/example/project/issues/73",
        "https://github.com/example/project/issues/0",
    ],
)
def test_issue_url_validation_rejects_invalid_issue_urls(url):
    with pytest.raises(IssueSelectionError):
        parse_issue_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/example/project/pull/73",
        "https://github.com/example/project/pulls/73",
    ],
)
def test_issue_url_validation_explicitly_rejects_pull_requests(url):
    with pytest.raises(PullRequestUrlError, match="pull request"):
        parse_issue_url(url)


def test_description_uses_actual_issue_context_and_editable_placeholders():
    draft = generate_pull_request_description(
        {
            "title": ISSUE_PAYLOAD["title"],
            "number": ISSUE_PAYLOAD["number"],
            "url": ISSUE_PAYLOAD["html_url"],
        }
    )
    for section in (
        "Summary",
        "Related issue",
        "Problem being addressed",
        "Proposed solution",
        "Implementation details",
        "Testing performed",
        "Screenshots (optional)",
        "Additional notes (optional)",
    ):
        assert f"## {section}" in draft
    assert "Improve command-line error output" in draft
    assert "#73" in draft
    assert ISSUE_PAYLOAD["html_url"] in draft
    assert "[List only the tests you actually ran" in draft
    assert "Closes #73" not in draft


def test_valid_issue_retrieval_builds_context_and_description():
    result = asyncio.run(
        prepare_pull_request(
            client_for(httpx.Response(200, json=ISSUE_PAYLOAD)),
            issue_url="https://github.com/example/project/issues/73",
        )
    )
    assert result["issue"] == {
        "title": ISSUE_PAYLOAD["title"],
        "number": 73,
        "repository": "example/project",
        "description": ISSUE_PAYLOAD["body"],
        "labels": ["good first issue", "cli"],
        "url": ISSUE_PAYLOAD["html_url"],
    }
    assert "Improve command-line error output" in result["draft_description"]


def test_repository_url_and_issue_number_selection_retrieves_issue():
    result = asyncio.run(
        prepare_pull_request(
            client_for(httpx.Response(200, json=ISSUE_PAYLOAD)),
            repository_url="https://github.com/example/project",
            issue_number=73,
        )
    )
    assert result["issue"]["number"] == 73


def test_ambiguous_or_incomplete_selection_is_rejected():
    client = client_for(httpx.Response(200, json=ISSUE_PAYLOAD))
    with pytest.raises(IssueSelectionError, match="Provide an issue URL"):
        asyncio.run(prepare_pull_request(client))
    with pytest.raises(IssueSelectionError, match="both a repository URL and issue number"):
        asyncio.run(prepare_pull_request(client, repository_url="https://github.com/example/project"))
    with pytest.raises(IssueSelectionError, match="not both"):
        asyncio.run(
            prepare_pull_request(
                client,
                issue_url="https://github.com/example/project/issues/73",
                repository_url="https://github.com/example/project",
                issue_number=73,
            )
        )


def test_private_repository_is_refused():
    with pytest.raises(PrivateRepositoryError):
        asyncio.run(
            prepare_pull_request(
                client_for(httpx.Response(200, json=ISSUE_PAYLOAD), private=True),
                repository_url="https://github.com/example/project",
                issue_number=73,
            )
        )


def test_issue_endpoint_returns_actual_issue_context_and_draft():
    response = request_api(
        "/api/pull-request-prep/issue",
        {"issue_url": "https://github.com/example/project/issues/73"},
        client_for(httpx.Response(200, json=ISSUE_PAYLOAD)),
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["issue"]["title"] == ISSUE_PAYLOAD["title"]
    assert payload["issue"]["description"] == ISSUE_PAYLOAD["body"]
    assert "## Testing performed" in payload["draft_description"]


def test_issue_endpoint_rejects_pull_request_url():
    response = request_api(
        "/api/pull-request-prep/issue",
        {"issue_url": "https://github.com/example/project/pull/73"},
        client_for(httpx.Response(200, json=ISSUE_PAYLOAD)),
    )
    assert response.status_code == 422
    assert "pull request" in response.json()["detail"]


def test_issue_endpoint_rejects_pull_request_returned_by_github_issues_api():
    pull_request_payload = {
        **ISSUE_PAYLOAD,
        "pull_request": {"url": "https://api.github.com/repos/example/project/pulls/73"},
    }
    response = request_api(
        "/api/pull-request-prep/issue",
        {"repository_url": "https://github.com/example/project", "issue_number": "73"},
        client_for(httpx.Response(200, json=pull_request_payload)),
    )
    assert response.status_code == 422
    assert "not an issue" in response.json()["detail"]


def test_issue_endpoint_reports_missing_issue():
    response = request_api(
        "/api/pull-request-prep/issue",
        {"repository_url": "https://github.com/example/project", "issue_number": "73"},
        client_for(None),
    )
    assert response.status_code == 404
    assert "Issue #73 was not found" in response.json()["detail"]


def test_issue_endpoint_refuses_private_repository():
    response = request_api(
        "/api/pull-request-prep/issue",
        {"repository_url": "https://github.com/example/project", "issue_number": "73"},
        client_for(httpx.Response(200, json=ISSUE_PAYLOAD), private=True),
    )
    assert response.status_code == 403


def test_issue_endpoint_handles_rate_limit_and_network_error():
    def rate_limit_handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/repos/example/project":
            return httpx.Response(403, json={"message": "rate limit exceeded"}, headers={"x-ratelimit-remaining": "0"})
        raise AssertionError("Issue request should not be made after a rate limit")

    rate_limited = request_api(
        "/api/pull-request-prep/issue",
        {"repository_url": "https://github.com/example/project", "issue_number": "73"},
        GitHubClient(transport=httpx.MockTransport(rate_limit_handler)),
    )
    assert rate_limited.status_code == 429

    def network_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    unavailable = request_api(
        "/api/pull-request-prep/issue",
        {"repository_url": "https://github.com/example/project", "issue_number": "73"},
        GitHubClient(transport=httpx.MockTransport(network_handler)),
    )
    assert unavailable.status_code == 503
