from typing import Any

import httpx


class GitHubAPIError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


class GitHubClient:
    """Small server-side client for the public GitHub REST API."""

    api_url = "https://api.github.com"

    def __init__(
        self,
        token: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.token = token
        self.transport = transport

    async def get_repository(self, owner: str, repository: str) -> dict[str, Any]:
        return await self._get_json(f"repos/{owner}/{repository}")

    async def get_issue(self, owner: str, repository: str, issue_number: int) -> dict[str, Any]:
        return await self._get_json(f"repos/{owner}/{repository}/issues/{issue_number}")

    async def search_issues(
        self,
        query: str,
        page: int,
        per_page: int,
    ) -> dict[str, Any]:
        return await self._get_json(
            "search/issues",
            params={
                "q": query,
                "sort": "updated",
                "order": "desc",
                "page": page,
                "per_page": per_page,
            },
        )

    async def get_readme(self, owner: str, repository: str) -> dict[str, Any]:
        path = f"repos/{owner}/{repository}/readme"
        data = await self._get_json(path)
        if data.get("encoding") == "none" or not data.get("content"):
            raw_content = await self._get_text(path, accept="application/vnd.github.raw+json")
            data["content"] = raw_content
            data["encoding"] = "utf-8"
        return data

    async def _get_json(
        self,
        path: str,
        params: dict[str, str | int] | None = None,
    ) -> dict[str, Any]:
        response = await self._get_response(path, params=params)

        try:
            data = response.json()
        except ValueError as error:
            raise GitHubAPIError(502, "GitHub returned an unreadable response.") from error

        if not isinstance(data, dict):
            raise GitHubAPIError(502, "GitHub returned an unexpected response.")
        return data

    async def _get_text(self, path: str, accept: str) -> str:
        response = await self._get_response(path, accept=accept)
        return response.text

    async def _get_response(
        self,
        path: str,
        params: dict[str, str | int] | None = None,
        accept: str = "application/vnd.github+json",
    ) -> httpx.Response:
        headers = {
            "Accept": accept,
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "RepoPilot",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"

        try:
            async with httpx.AsyncClient(timeout=10.0, transport=self.transport) as client:
                response = await client.get(
                    f"{self.api_url}/{path}",
                    headers=headers,
                    params=params,
                )
        except httpx.TimeoutException as error:
            raise GitHubAPIError(503, "GitHub did not respond in time. Please try again.") from error
        except httpx.RequestError as error:
            raise GitHubAPIError(503, "Could not connect to GitHub. Please try again.") from error

        if response.status_code >= 400:
            self._raise_response_error(response)

        return response

    @staticmethod
    def _raise_response_error(response: httpx.Response) -> None:
        if response.status_code == 404:
            raise GitHubAPIError(404, "Repository not found. Check the URL and confirm the repository is public.")

        body = response.text.lower()
        rate_limited = response.status_code == 429 or (
            response.status_code == 403
            and (response.headers.get("x-ratelimit-remaining") == "0" or "rate limit" in body)
        )
        if rate_limited:
            raise GitHubAPIError(429, "GitHub API rate limit reached. Please wait and try again.")
        if response.status_code == 403:
            raise GitHubAPIError(403, "GitHub denied this request. Please try again later.")

        raise GitHubAPIError(502, "GitHub could not complete the repository request.")
