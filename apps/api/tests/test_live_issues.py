import asyncio
import os

import pytest
from dotenv import load_dotenv

from app.integrations.github import GitHubClient
from app.services.issues import search_beginner_issues


@pytest.mark.skipif(
    os.getenv("REPOPILOT_RUN_LIVE_GITHUB_TESTS") != "1",
    reason="Set REPOPILOT_RUN_LIVE_GITHUB_TESTS=1 to search the public GitHub API.",
)
def test_beginner_issue_search_returns_live_public_issues():
    load_dotenv()
    result = asyncio.run(
        search_beginner_issues(
            GitHubClient(token=os.getenv("GITHUB_TOKEN")),
            ["good-first-issue", "help-wanted"],
            None,
            page=1,
        )
    )

    assert result["total_count"] > 0
    assert result["items"]
    assert all("/issues/" in item["url"] for item in result["items"])
    assert all("/pull/" not in item["url"] for item in result["items"])
    requested_labels = {"good first issue", "help wanted"}
    assert any(requested_labels.intersection(label.lower() for label in item["labels"]) for item in result["items"])
