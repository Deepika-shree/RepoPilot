import asyncio
import base64

import httpx
import pytest

from app.api.dependencies import get_github_client
from app.integrations.github import GitHubAPIError, GitHubClient
from app.main import app
from app.services.setup_guide import SetupGuideError, extract_setup_guide, get_repository_setup_guide


def encoded_readme(name: str, content: str, url: str = "https://github.com/example/project/blob/main/README.md"):
    return {
        "type": "file",
        "name": name,
        "path": name,
        "encoding": "base64",
        "content": base64.b64encode(content.encode()).decode(),
        "html_url": url,
    }


def mocked_client(readme_response: httpx.Response | None):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/repos/example/project":
            return httpx.Response(
                200,
                json={"name": "project", "private": False, "html_url": "https://github.com/example/project"},
            )
        if request.url.path == "/repos/example/project/readme":
            return readme_response or httpx.Response(404, json={"message": "Not Found"})
        raise AssertionError(f"Unexpected GitHub request: {request.url}")

    return GitHubClient(transport=httpx.MockTransport(handler))


def request_api(path: str, params: dict[str, str], github_client: GitHubClient) -> httpx.Response:
    app.dependency_overrides[get_github_client] = lambda: github_client

    async def send_request() -> httpx.Response:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.get(path, params=params)

    try:
        return asyncio.run(send_request())
    finally:
        app.dependency_overrides.clear()


def test_markdown_readme_extracts_sections_commands_and_source_order():
    content = """# Sample project

## Prerequisites
Requires Python 3.12 and Node.js 22.

## Installation
Run these commands in order:

```bash
git clone https://github.com/example/project.git
cd project
python -m pip install -r requirements.txt
```

## Configuration
Copy `.env.example` to `.env` and set the documented values.

## Running
Start the local server with `npm run dev`.

## Testing
Run `pytest` before opening a pull request.
"""
    guide = extract_setup_guide(encoded_readme("README.md", content))
    sections = {section["key"]: section["instructions"] for section in guide["sections"]}

    assert len(guide["sections"]) == 5
    assert sections["prerequisites"][0]["content"] == "Requires Python 3.12 and Node.js 22."
    assert [item["content"] for item in sections["installation"] if item["kind"] == "command"] == [
        "git clone https://github.com/example/project.git",
        "cd project",
        "python -m pip install -r requirements.txt",
    ]
    assert sections["configuration"][0]["kind"] == "text"
    assert [item["content"] for item in sections["running"] if item["kind"] == "command"] == ["npm run dev"]
    assert [item["content"] for item in sections["testing"] if item["kind"] == "command"] == ["pytest"]
    assert all(item["source_section"] for section in sections.values() for item in section)
    assert sections["installation"][0]["source_section"] == "Sample project > Installation"


def test_configuration_code_block_is_preserved_as_readme_content():
    content = "## Configuration\n\n```dotenv\nAPP_ENV=development\nAPI_URL=http://localhost:8000\n```\n"
    guide = extract_setup_guide(encoded_readme("README.md", content))
    configuration = next(section["instructions"] for section in guide["sections"] if section["key"] == "configuration")
    assert configuration[0]["kind"] == "text"
    assert configuration[0]["content"] == "APP_ENV=development\nAPI_URL=http://localhost:8000"


def test_database_setup_instructions_are_organized_under_configuration():
    content = "## Database\n\nStart PostgreSQL with `docker compose up -d` and set `DATABASE_URL` in `.env`.\n"
    guide = extract_setup_guide(encoded_readme("README.md", content))
    sections = {section["key"]: section["instructions"] for section in guide["sections"]}
    assert sections["configuration"]
    assert any(item["kind"] == "command" and item["content"] == "docker compose up -d" for item in sections["running"])


def test_readme_without_setup_sections_keeps_all_categories_empty():
    guide = extract_setup_guide(encoded_readme("README.md", "# Project\n\nA small utility library."))
    assert all(not section["instructions"] for section in guide["sections"])


def test_rst_readme_extracts_underlined_headings_and_code_block():
    content = """Requirements
============
Python 3.11 is required.

Installation
============
.. code-block:: bash

    pip install -r requirements.txt

Testing
=======
Run `pytest`.
"""
    guide = extract_setup_guide(encoded_readme("README.rst", content))
    sections = {section["key"]: section["instructions"] for section in guide["sections"]}
    assert sections["prerequisites"][0]["content"] == "Python 3.11 is required."
    assert sections["installation"][0]["content"] == "pip install -r requirements.txt"
    assert sections["installation"][0]["kind"] == "command"
    assert sections["testing"][0]["content"] == "Run pytest."


def test_plain_text_readme_extracts_heading_and_command_lines():
    content = """Requirements:
Python 3.10 or newer.

Installation:
pip install repopilot
"""
    guide = extract_setup_guide(encoded_readme("README.txt", content))
    sections = {section["key"]: section["instructions"] for section in guide["sections"]}
    assert sections["prerequisites"][0]["content"] == "Python 3.10 or newer."
    assert any(item["kind"] == "command" and item["content"] == "pip install repopilot" for item in sections["installation"])


def test_asciidoc_readme_extracts_sections_and_shell_commands():
    content = """= Project

== Setup
[source,bash]
----
npm install
npm run dev
----
"""
    guide = extract_setup_guide(encoded_readme("README.adoc", content))
    installation = next(section["instructions"] for section in guide["sections"] if section["key"] == "installation")
    running = next(section["instructions"] for section in guide["sections"] if section["key"] == "running")
    assert [item["content"] for item in installation] == ["npm install"]
    assert [item["content"] for item in running] == ["npm run dev"]


@pytest.mark.parametrize(
    ("name", "encoding", "content", "status_code"),
    [
        ("README.pdf", "base64", "YQ==", 415),
        ("README.md", "base64", "not valid base64!", 502),
        ("README.md", "base64", "//79", 502),
        ("README.md", "rot13", "text", 415),
    ],
)
def test_unsupported_or_malformed_readme_content_is_reported(name, encoding, content, status_code):
    readme = {"name": name, "encoding": encoding, "content": content, "html_url": "https://github.com/example/project"}
    with pytest.raises(SetupGuideError) as error:
        extract_setup_guide(readme)
    assert error.value.status_code == status_code


def test_readme_retrieval_uses_repository_and_readme_github_endpoints():
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path)
        if request.url.path == "/repos/example/project":
            return httpx.Response(200, json={"name": "project", "private": False, "html_url": "https://github.com/example/project"})
        if request.url.path == "/repos/example/project/readme":
            return httpx.Response(200, json=encoded_readme("README.md", "## Testing\nRun `pytest`."))
        raise AssertionError(f"Unexpected GitHub request: {request.url}")

    guide = asyncio.run(get_repository_setup_guide(GitHubClient(transport=httpx.MockTransport(handler)), "https://github.com/example/project"))
    assert calls == ["/repos/example/project", "/repos/example/project/readme"]
    assert guide["readme_name"] == "README.md"
    assert guide["readme_url"] == "https://github.com/example/project/blob/main/README.md"


def test_readme_endpoint_uses_raw_representation_for_large_readme_content():
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.headers.get("accept", ""))
        if len(calls) == 1:
            return httpx.Response(200, json={"name": "README.md", "encoding": "none", "content": "", "html_url": "https://github.com/example/project/blob/main/README.md"})
        return httpx.Response(200, text="# Project\n")

    readme = asyncio.run(GitHubClient(transport=httpx.MockTransport(handler)).get_readme("example", "project"))
    assert readme["content"] == "# Project\n"
    assert readme["encoding"] == "utf-8"
    assert calls[1] == "application/vnd.github.raw+json"


def test_setup_guide_api_reports_missing_readme():
    response = request_api(
        "/api/repositories/setup-guide",
        {"url": "https://github.com/example/project"},
        mocked_client(None),
    )
    assert response.status_code == 404
    assert "does not have a README" in response.json()["detail"]


def test_setup_guide_api_refuses_private_repository_even_with_server_token():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"name": "project", "private": True, "html_url": "https://github.com/example/project"})

    response = request_api(
        "/api/repositories/setup-guide",
        {"url": "https://github.com/example/project"},
        GitHubClient(token="server-only", transport=httpx.MockTransport(handler)),
    )
    assert response.status_code == 403
    assert "public repositories only" in response.json()["detail"]


def test_setup_guide_api_returns_structured_instructions():
    content = "## Installation\n\n```bash\nnpm install\n```\n"
    response = request_api(
        "/api/repositories/setup-guide",
        {"url": "https://github.com/example/project"},
        mocked_client(httpx.Response(200, json=encoded_readme("README.md", content))),
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["repository"] == "project"
    assert payload["readme_url"].endswith("README.md")
    installation = next(section for section in payload["sections"] if section["key"] == "installation")
    assert installation["instructions"][0]["content"] == "npm install"


def test_setup_guide_api_maps_malformed_readme_content_to_bad_gateway():
    readme = {"name": "README.md", "encoding": "base64", "content": "bad!", "html_url": "https://github.com/example/project/blob/main/README.md"}
    response = request_api(
        "/api/repositories/setup-guide",
        {"url": "https://github.com/example/project"},
        mocked_client(httpx.Response(200, json=readme)),
    )
    assert response.status_code == 502
    assert "malformed or unreadable" in response.json()["detail"]
