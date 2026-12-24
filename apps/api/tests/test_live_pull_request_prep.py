import asyncio
import os

import pytest
from dotenv import load_dotenv

from app.integrations.github import GitHubClient
from app.services.issues import search_beginner_issues
from app.services.pull_request_prep import prepare_pull_request


@pytest.mark.skipif(
    os.getenv("REPOPILOT_RUN_LIVE_GITHUB_TESTS") != "1",
    reason="Set REPOPILOT_RUN_LIVE_GITHUB_TESTS=1 to retrieve a public issue from GitHub.",
)
def test_pull_request_prep_uses_a_live_public_issue():
    load_dotenv()
    github_client = GitHubClient(token=os.getenv("GITHUB_TOKEN"))
    issues = asyncio.run(
        search_beginner_issues(
            github_client,
            ["good-first-issue", "help-wanted"],
            None,
            page=1,
        )
    )
    selected_issue = issues["items"][0]
    prepared = asyncio.run(prepare_pull_request(github_client, issue_url=selected_issue["url"]))

    assert prepared["issue"]["url"] == selected_issue["url"]
    assert prepared["issue"]["title"] == selected_issue["title"]
    assert f"#{prepared['issue']['number']}" in prepared["draft_description"]
