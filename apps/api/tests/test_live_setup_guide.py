import asyncio
import os

import pytest
from dotenv import load_dotenv

from app.integrations.github import GitHubClient
from app.services.setup_guide import get_repository_setup_guide


@pytest.mark.skipif(
    os.getenv("REPOPILOT_RUN_LIVE_GITHUB_TESTS") != "1",
    reason="Set REPOPILOT_RUN_LIVE_GITHUB_TESTS=1 to retrieve public GitHub READMEs.",
)
@pytest.mark.parametrize(
    ("url", "repository", "expected_command"),
    [
        ("https://github.com/octocat/Hello-World", "Hello-World", None),
        ("https://github.com/psf/requests", "requests", "python -m pip install requests"),
    ],
)
def test_setup_guide_reads_live_public_repository_readmes(url, repository, expected_command):
    load_dotenv()
    guide = asyncio.run(
        get_repository_setup_guide(
            GitHubClient(token=os.getenv("GITHUB_TOKEN")),
            url,
        )
    )
    assert guide["repository"].lower() == repository.lower()
    assert guide["readme_url"].startswith("https://github.com/")
    assert len(guide["sections"]) == 5
    extracted = [item for section in guide["sections"] for item in section["instructions"]]
    assert all(item["source_section"] for item in extracted)
    if expected_command:
        assert expected_command in {item["content"] for item in extracted if item["kind"] == "command"}
