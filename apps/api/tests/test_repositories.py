import asyncio

import httpx
import pytest

from app.api.dependencies import get_github_client
from app.integrations.github import GitHubAPIError, GitHubClient
from app.main import app
from app.services.repositories import RepositoryUrlError, parse_repository_url

REPOSITORY_PAYLOAD = {
    "name": "sample-repo",
    "owner": {"login": "sample-owner"},
    "description": "A sample public repository.",
    "language": "Python",
    "stargazers_count": 123,
    "forks_count": 45,
    "open_issues_count": 6,
    "created_at": "2020-01-02T03:04:05Z",
    "html_url": "https://github.com/sample-owner/sample-repo",
}


def request_api(path, params, github_client):
    app.dependency_overrides[get_github_client] = lambda: github_client

    async def send_request():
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
        ("https://github.com/owner/repository", ("owner", "repository")),
        ("https://www.github.com/owner/repository", ("owner", "repository")),
        ("https://github.com/owner/repository/", ("owner", "repository")),
        ("https://github.com/owner/repository.git", ("owner", "repository")),
        (" https://github.com/owner/repository ", ("owner", "repository")),
    ],
)
def test_parse_repository_url_accepts_public_repository_urls(url, expected):
    assert parse_repository_url(url) == expected


@pytest.mark.parametrize(
    "url",
    [
        "",
        "owner/repository",
        "http://github.com/owner/repository",
        "https://notgithub.com/owner/repository",
        "https://github.com/owner",
        "https://github.com//owner/repository",
        "https://github.com/owner/repository/issues",
        "https://github.com/owner/repository?tab=readme",
        "https://github.com/owner/repository#readme",
        "https://user@github.com/owner/repository",
    ],
)
def test_parse_repository_url_rejects_invalid_urls(url):
    with pytest.raises(RepositoryUrlError):
        parse_repository_url(url)


def test_analysis_endpoint_returns_actual_repository_fields_from_github_response():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/repos/sample-owner/sample-repo"
        return httpx.Response(200, json=REPOSITORY_PAYLOAD)

    github_client = GitHubClient(transport=httpx.MockTransport(handler))
    response = request_api(
        "/api/repositories/analyze",
        {"url": "https://github.com/sample-owner/sample-repo"},
        github_client,
    )

    assert response.status_code == 200
    assert response.json() == {
        "name": "sample-repo",
        "owner": "sample-owner",
        "description": "A sample public repository.",
        "language": "Python",
        "stars": 123,
        "forks": 45,
        "open_issues": 6,
        "created_at": "2020-01-02T03:04:05Z",
        "url": "https://github.com/sample-owner/sample-repo",
    }


def test_invalid_url_returns_validation_error_without_requesting_github():
    def handler(request: httpx.Request) -> httpx.Response:
        pytest.fail("GitHub should not be called for an invalid repository URL")

    response = request_api(
        "/api/repositories/analyze",
        {"url": "https://github.com/owner/repository/issues"},
        GitHubClient(transport=httpx.MockTransport(handler)),
    )

    assert response.status_code == 422
    assert "repository URL" in response.json()["detail"]


@pytest.mark.parametrize(
    ("status_code", "body", "headers", "expected_status"),
    [
        (404, {"message": "Not Found"}, {}, 404),
        (403, {"message": "Forbidden"}, {}, 403),
        (403, {"message": "API rate limit exceeded"}, {}, 429),
        (429, {"message": "Too Many Requests"}, {}, 429),
    ],
)
def test_github_http_responses_map_to_clear_api_errors(status_code, body, headers, expected_status):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=body, headers=headers)

    client = GitHubClient(transport=httpx.MockTransport(handler))
    with pytest.raises(GitHubAPIError) as error:
        asyncio.run(client.get_repository("owner", "repository"))
    assert error.value.status_code == expected_status


def test_github_rate_limit_header_maps_to_rate_limit_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"message": "Forbidden"}, headers={"x-ratelimit-remaining": "0"})

    client = GitHubClient(transport=httpx.MockTransport(handler))
    with pytest.raises(GitHubAPIError) as error:
        asyncio.run(client.get_repository("owner", "repository"))
    assert error.value.status_code == 429


def test_github_network_failure_maps_to_service_unavailable():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline", request=request)

    client = GitHubClient(transport=httpx.MockTransport(handler))
    with pytest.raises(GitHubAPIError) as error:
        asyncio.run(client.get_repository("owner", "repository"))
    assert error.value.status_code == 503
