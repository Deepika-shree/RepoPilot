import asyncio
import os

import pytest
from dotenv import load_dotenv

from app.integrations.github import GitHubClient
from app.services.repositories import analyze_repository


@pytest.mark.skipif(
    os.getenv("REPOPILOT_RUN_LIVE_GITHUB_TESTS") != "1",
    reason="Set REPOPILOT_RUN_LIVE_GITHUB_TESTS=1 to make a request to the public GitHub API.",
)
@pytest.mark.parametrize(
    ("url", "expected_owner", "expected_name"),
    [
        ("https://github.com/octocat/Hello-World", "octocat", "hello-world"),
        ("https://github.com/psf/requests", "psf", "requests"),
    ],
)
def test_public_repository_can_be_analyzed_live(url, expected_owner, expected_name):
    load_dotenv()
    details = asyncio.run(
        analyze_repository(
            url,
            GitHubClient(token=os.getenv("GITHUB_TOKEN")),
        )
    )

    assert details["owner"].lower() == expected_owner
    assert details["name"].lower() == expected_name
    assert details["url"].startswith("https://github.com/")
