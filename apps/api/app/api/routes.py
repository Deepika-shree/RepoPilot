from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.dependencies import get_github_client
from app.api.schemas import (
    IssueSearchPage,
    PullRequestPreparation,
    RepositoryDetails,
    RepositorySetupGuide,
)
from app.integrations.github import GitHubAPIError, GitHubClient
from app.services.repositories import RepositoryUrlError, analyze_repository
from app.services.issues import IssueFilterError, search_beginner_issues
from app.services.setup_guide import SetupGuideError, get_repository_setup_guide
from app.services.pull_request_prep import (
    IssueSelectionError,
    PrivateRepositoryError,
    prepare_pull_request,
)

router = APIRouter()


@router.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    """Report that the API process is responding."""
    return {"status": "ok"}


@router.get("/api/repositories/analyze", response_model=RepositoryDetails, tags=["repositories"])
async def analyze_repository_endpoint(
    url: str,
    github_client: GitHubClient = Depends(get_github_client),
) -> RepositoryDetails:
    try:
        details = await analyze_repository(url, github_client)
    except RepositoryUrlError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except GitHubAPIError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error

    return RepositoryDetails(**details)


@router.get("/api/issues/search", response_model=IssueSearchPage, tags=["issues"])
async def search_issues_endpoint(
    labels: list[str] | None = Query(default=None),
    language: str | None = None,
    page: int = Query(default=1, ge=1, le=50),
    github_client: GitHubClient = Depends(get_github_client),
) -> IssueSearchPage:
    try:
        result = await search_beginner_issues(github_client, labels, language, page)
    except IssueFilterError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except GitHubAPIError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error

    return IssueSearchPage(**result)


@router.get("/api/repositories/setup-guide", response_model=RepositorySetupGuide, tags=["repositories"])
async def repository_setup_guide_endpoint(
    url: str,
    github_client: GitHubClient = Depends(get_github_client),
) -> RepositorySetupGuide:
    try:
        guide = await get_repository_setup_guide(github_client, url)
    except RepositoryUrlError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except SetupGuideError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error
    except GitHubAPIError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error

    return RepositorySetupGuide(**guide)


@router.get("/api/pull-request-prep/issue", response_model=PullRequestPreparation, tags=["pull request prep"])
async def pull_request_issue_endpoint(
    issue_url: str | None = None,
    repository_url: str | None = None,
    issue_number: int | None = Query(default=None, ge=1),
    github_client: GitHubClient = Depends(get_github_client),
) -> PullRequestPreparation:
    try:
        preparation = await prepare_pull_request(
            github_client,
            issue_url=issue_url,
            repository_url=repository_url,
            issue_number=issue_number,
        )
    except IssueSelectionError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    except PrivateRepositoryError as error:
        raise HTTPException(status_code=403, detail=str(error)) from error
    except GitHubAPIError as error:
        raise HTTPException(status_code=error.status_code, detail=error.message) from error

    return PullRequestPreparation(**preparation)
