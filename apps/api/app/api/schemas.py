from datetime import datetime
from typing import Literal

from pydantic import BaseModel, HttpUrl


class RepositoryDetails(BaseModel):
    name: str
    owner: str
    description: str | None
    language: str | None
    stars: int
    forks: int
    open_issues: int
    created_at: datetime
    url: HttpUrl


class BeginnerIssue(BaseModel):
    title: str
    repository: str
    number: int
    labels: list[str]
    excerpt: str
    updated_at: datetime
    url: HttpUrl


class IssueSearchPage(BaseModel):
    items: list[BeginnerIssue]
    total_count: int
    page: int
    per_page: int
    has_more: bool


class SetupInstruction(BaseModel):
    kind: Literal["text", "command"]
    content: str
    source_section: str


class SetupGuideSection(BaseModel):
    key: str
    title: str
    instructions: list[SetupInstruction]


class RepositorySetupGuide(BaseModel):
    owner: str
    repository: str
    repository_url: HttpUrl
    readme_name: str
    readme_url: HttpUrl
    sections: list[SetupGuideSection]


class PullRequestIssueContext(BaseModel):
    title: str
    number: int
    repository: str
    description: str
    labels: list[str]
    url: HttpUrl


class PullRequestPreparation(BaseModel):
    issue: PullRequestIssueContext
    draft_description: str
