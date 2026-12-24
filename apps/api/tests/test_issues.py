import asyncio

import httpx
import pytest

from app.api.dependencies import get_github_client
from app.integrations.github import GitHubAPIError, GitHubClient
from app.main import app
from app.services.issues import IssueFilterError, build_issue_query, search_beginner_issues

SEARCH_PAYLOAD = {
    "total_count": 41,
    "incomplete_results": False,
    "items": [
        {
            "title": "Add a clear setup example",
            "number": 27,
            "body": "Please add a [short example](https://example.com) for `new contributors`.\n\nThanks!",
            "updated_at": "2026-12-20T11:30:00Z",
            "html_url": "https://github.com/example/project/issues/27",
            "repository_url": "https://api.github.com/repos/example/project",
            "labels": [{"name": "good first issue"}, {"name": "help wanted"}],
        },
        {
            "title": "A pull request-shaped search result",
            "number": 28,
            "body": "This should never show in the finder.",
            "updated_at": "2026-12-21T11:30:00Z",
            "html_url": "https://github.com/example/project/pull/28",
            "repository_url": "https://api.github.com/repos/example/project",
            "labels": [{"name": "help wanted"}],
            "pull_request": {"url": "https://api.github.com/repos/example/project/pulls/28"},
        },
    ],
}


def request_api(path: str, params: dict[str, str | list[str]], github_client: GitHubClient) -> httpx.Response:
    app.dependency_overrides[get_github_client] = lambda: github_client

    async def send_request() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.get(path, params=params)

    try:
        return asyncio.run(send_request())
    finally:
        app.dependency_overrides.clear()


def test_query_uses_public_open_issues_and_or_label_filter_with_language():
    query = build_issue_query(["good-first-issue", "help-wanted"], "C++")
    assert query == 'is:issue is:open is:public label:"good first issue","help wanted" language:"C++"'


@pytest.mark.parametrize(
    ("labels", "language"),
    [
        ([], None),
        (["beginner"], None),
        (["good-first-issue"], 'Python" is:private'),
        (["help-wanted"], "x" * 51),
    ],
)
def test_invalid_filters_are_rejected(labels, language):
    with pytest.raises(IssueFilterError):
        build_issue_query(labels, language)


def test_search_service_shapes_issues_and_excludes_pull_requests_and_paginates():
    captured: dict[str, str | int] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured.update(dict(request.url.params))
        return httpx.Response(200, json=SEARCH_PAYLOAD)

    result = asyncio.run(
        search_beginner_issues(
            GitHubClient(transport=httpx.MockTransport(handler)),
            ["good-first-issue", "help-wanted"],
            "Python",
            page=2,
        )
    )

    assert captured["page"] == "2"
    assert captured["per_page"] == "20"
    assert captured["sort"] == "updated"
    assert captured["order"] == "desc"
    assert 'label:"good first issue","help wanted"' in captured["q"]
    assert "language:\"Python\"" in captured["q"]
    assert result["page"] == 2
    assert result["per_page"] == 20
    assert result["has_more"] is True
    assert len(result["items"]) == 1
    assert result["items"][0] == {
        "title": "Add a clear setup example",
        "repository": "example/project",
        "number": 27,
        "labels": ["good first issue", "help wanted"],
        "excerpt": "Please add a short example for new contributors. Thanks!",
        "updated_at": "2026-12-20T11:30:00Z",
        "url": "https://github.com/example/project/issues/27",
    }


def test_issue_search_endpoint_returns_empty_page_without_fake_results():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"total_count": 0, "items": []})

    response = request_api(
        "/api/issues/search",
        {"labels": ["help-wanted"]},
        GitHubClient(transport=httpx.MockTransport(handler)),
    )

    assert response.status_code == 200
    assert response.json() == {
        "items": [],
        "total_count": 0,
        "page": 1,
        "per_page": 20,
        "has_more": False,
    }


def test_issue_search_endpoint_validates_filters():
    def handler(request: httpx.Request) -> httpx.Response:
        pytest.fail("GitHub should not be called with invalid filters")

    response = request_api(
        "/api/issues/search",
        {"labels": ["not-a-supported-label"]},
        GitHubClient(transport=httpx.MockTransport(handler)),
    )

    assert response.status_code == 422
    assert "Choose good first issue" in response.json()["detail"]


@pytest.mark.parametrize(
    ("status_code", "headers", "expected_status"),
    [
        (403, {"x-ratelimit-remaining": "0"}, 429),
        (429, {}, 429),
        (403, {}, 403),
    ],
)
def test_issue_search_handles_rate_limit_and_permission_errors(status_code, headers, expected_status):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json={"message": "Request denied"}, headers=headers)

    response = request_api(
        "/api/issues/search",
        {"labels": ["help-wanted"]},
        GitHubClient(transport=httpx.MockTransport(handler)),
    )

    assert response.status_code == expected_status
    assert response.json()["detail"]


def test_issue_search_handles_network_failure():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    response = request_api(
        "/api/issues/search",
        {"labels": ["help-wanted"]},
        GitHubClient(transport=httpx.MockTransport(handler)),
    )

    assert response.status_code == 503
    assert "connect to GitHub" in response.json()["detail"]


def test_last_page_does_not_offer_more_results():
    payload = {"total_count": 21, "items": SEARCH_PAYLOAD["items"][:1]}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=payload)

    result = asyncio.run(
        search_beginner_issues(
            GitHubClient(transport=httpx.MockTransport(handler)),
            ["good-first-issue"],
            None,
            page=2,
        )
    )
    assert result["has_more"] is False
