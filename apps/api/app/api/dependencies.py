from app.core.config import get_github_token
from app.integrations.github import GitHubClient


def get_github_client() -> GitHubClient:
    """Create the GitHub API adapter with server-side configuration."""
    return GitHubClient(token=get_github_token())
