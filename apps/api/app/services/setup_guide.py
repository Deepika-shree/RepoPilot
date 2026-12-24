import base64
import binascii
import re
from pathlib import PurePosixPath
from typing import Any, Literal

from app.integrations.github import GitHubAPIError, GitHubClient
from app.services.repositories import RepositoryUrlError, parse_repository_url

SETUP_SECTIONS = (
    ("prerequisites", "Prerequisites"),
    ("installation", "Installation"),
    ("configuration", "Configuration"),
    ("running", "Running the project"),
    ("testing", "Testing"),
)
SUPPORTED_README_SUFFIXES = {".md", ".markdown", ".rst", ".txt", ".adoc", ".asciidoc"}
_MARKDOWN_HEADING = re.compile(r"^\s*(#{1,6})\s+(.+?)\s*#*\s*$")
_ASCIIDOC_HEADING = re.compile(r"^(={1,6})\s+(.+?)\s*$")
_RST_UNDERLINE = re.compile(r"^\s*([=~^\"'`:+*#<>_-])\1{2,}\s*$")
_TEXT_HEADING = re.compile(
    r"^\s*(prerequisites?|requirements?|dependencies|installation|install|setup|getting started|"
    r"configuration|environment|running|development|usage|testing|tests?)\s*:?\s*$",
    re.IGNORECASE,
)
_COMMAND_START = re.compile(
    r"^(?:npm|npx|pnpm|yarn|bun|pip(?:3|x)?|python(?:3)?|py|uv|poetry|conda|mamba|pytest|tox|"
    r"cargo|rustup|go|make|cmake|docker(?:-compose)?|git|mvn|gradle|\.\/gradlew|"
    r"dotnet|composer|bundle|rake|ruby|java|bash|sh|cd|export|source|brew|apt(?:-get)?|"
    r"sudo|terraform|kubectl|helm|mkdir|cp|copy-item|copy|set-executionpolicy|"
    r"alembic|manage\.py|php|deno|mix|rebar3|stack|cabal|swift|xcodebuild|curl|wget|"
    r"createdb|psql|mysql|mongosh|redis-cli|choco|scoop|winget)\b|"
    r"^(?:\.\.?/|\.\\|\$env:|[A-Za-z]:\\|\$\s+)",
    re.IGNORECASE,
)
_COMMAND_LANGUAGE = re.compile(r"^(?:sh|bash|zsh|shell|console|terminal|powershell|pwsh|ps1|cmd|batch)$", re.I)
_INLINE_COMMAND = re.compile(
    r"^(?:npm|npx|pnpm|yarn|bun|pip(?:3|x)?|python(?:3)?|py|uv|poetry|cargo|go|make|docker|git|"
    r"pytest|mvn|gradle|dotnet|composer|bundle|ruby|java|cd|export|source|\.\/|\.\\|alembic)\b",
    re.IGNORECASE,
)


class SetupGuideError(Exception):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message


def _decode_readme(readme: dict[str, Any]) -> tuple[str, str, str]:
    name = readme.get("name")
    content = readme.get("content")
    encoding = readme.get("encoding")
    readme_url = readme.get("html_url")
    if not all(isinstance(value, str) for value in (name, content, encoding, readme_url)):
        raise SetupGuideError(502, "GitHub returned incomplete README details.")

    suffix = PurePosixPath(name).suffix.lower()
    if suffix not in SUPPORTED_README_SUFFIXES and name.lower() != "readme":
        raise SetupGuideError(415, f"README format '{suffix or 'unknown'}' is not supported yet.")
    if not suffix:
        suffix = ".md"

    try:
        if encoding == "base64":
            compact_content = re.sub(r"\s+", "", content)
            decoded = base64.b64decode(compact_content, validate=True).decode("utf-8-sig")
        elif encoding == "utf-8":
            decoded = content
        else:
            raise SetupGuideError(415, "GitHub returned an unsupported README encoding.")
    except (binascii.Error, UnicodeDecodeError, ValueError) as error:
        raise SetupGuideError(502, "The README content from GitHub is malformed or unreadable.") from error

    return name, readme_url, decoded


def _heading_category(heading: str) -> str | None:
    value = heading.lower()
    if re.search(r"\b(test|testing|tests|verification|checks|quality)\b", value):
        return "testing"
    if re.search(r"\b(config|configuration|environment|\.env|settings|secrets|database|postgres|mysql|mongodb|redis|sqlite)\b", value):
        return "configuration"
    if re.search(r"\b(prerequisite|requirements?|dependencies|system requirements|software)\b", value):
        return "prerequisites"
    if re.search(r"\b(run|running|develop|development|usage|start|launch|serve)\b", value):
        return "running"
    if re.search(r"\b(install|installation|setup|getting started|quick ?start|build)\b", value):
        return "installation"
    return None


def _content_category(content: str) -> str | None:
    value = content.lower()
    if re.search(r"\b(test|testing|pytest|unittest|jest|vitest|cargo test|go test)\b", value):
        return "testing"
    if re.search(r"(\.env|environment variable|configuration|configure|config file|settings|database|postgres|mysql|mongodb|redis|sqlite)", value):
        return "configuration"
    if re.search(r"\b(prerequisite|requires?|required|requirement|dependencies|dependency|install python|node\.js|jdk|java version)\b", value):
        return "prerequisites"
    if re.search(r"\b(run|running|start|starting|develop|development server|launch|serve)\b|docker(?:-compose)?\s+(?:compose\s+)?up", value):
        return "running"
    if re.search(r"\b(install|installation|setup|getting started|quick ?start|clone|build)\b", value):
        return "installation"
    return None


def _text_category(source_heading: str, text: str) -> str | None:
    heading_category = _heading_category(source_heading)
    inferred_category = _content_category(text)
    if heading_category is None:
        return inferred_category
    if heading_category == "installation" and inferred_category in {"configuration", "running", "testing"}:
        return inferred_category
    return heading_category


def _clean_text(text: str) -> str:
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"(?:\*\*|__|~~|`)", "", text)
    text = re.sub(r"^\s{0,3}(?:[-*+]\s+|\d+[.)]\s+)", "", text, flags=re.MULTILINE)
    return "\n".join(line.strip() for line in text.splitlines()).strip()


def _readme_sections(content: str, suffix: str) -> list[tuple[str, str]]:
    lines = content.splitlines()
    sections: list[tuple[str, str]] = []
    heading_stack: list[tuple[int, str]] = []
    body: list[str] = []
    rst_level_by_marker: dict[str, int] = {}

    def flush() -> None:
        if body:
            source = " > ".join(title for _, title in heading_stack) or "README introduction"
            sections.append((source, "\n".join(body).strip()))
            body.clear()

    index = 0
    while index < len(lines):
        line = lines[index]
        markdown_match = _MARKDOWN_HEADING.match(line) if suffix in {".md", ".markdown", ".adoc"} else None
        asciidoc_match = _ASCIIDOC_HEADING.match(line) if suffix in {".adoc", ".asciidoc"} else None
        rst_match = _RST_UNDERLINE.match(lines[index + 1]) if suffix == ".rst" and index + 1 < len(lines) else None
        text_match = _TEXT_HEADING.match(line) if suffix == ".txt" else None

        if markdown_match:
            flush()
            level = len(markdown_match.group(1))
            heading = markdown_match.group(2).strip()
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, heading))
            index += 1
            continue
        if asciidoc_match:
            flush()
            level = len(asciidoc_match.group(1))
            heading = asciidoc_match.group(2).strip()
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, heading))
            index += 1
            continue
        if rst_match:
            flush()
            marker = rst_match.group(1)
            level = rst_level_by_marker.setdefault(marker, len(rst_level_by_marker) + 1)
            while heading_stack and heading_stack[-1][0] >= level:
                heading_stack.pop()
            heading_stack.append((level, line.strip()))
            index += 2
            continue
        if text_match:
            flush()
            heading_stack = [(1, text_match.group(1).strip().rstrip(":"))]
            index += 1
            continue

        if suffix == ".rst" and re.match(r"^\s*\.\. code-block::\s*([\w+-]+)\s*$", line):
            flush()
            language = re.match(r"^\s*\.\. code-block::\s*([\w+-]+)\s*$", line).group(1)
            index += 1
            while index < len(lines) and not lines[index].strip():
                index += 1
            code_lines: list[str] = []
            while index < len(lines) and (not lines[index].strip() or lines[index].startswith((" ", "\t"))):
                code_lines.append(lines[index][4:] if lines[index].startswith("    ") else lines[index].lstrip())
                index += 1
            body.extend([f"```{language}", *code_lines, "```"])
            continue

        body.append(line)
        index += 1

    flush()
    return sections


def _body_blocks(body: str) -> list[tuple[Literal["text", "code"], str, str]]:
    lines = body.splitlines()
    blocks: list[tuple[Literal["text", "code"], str, str]] = []
    text_lines: list[str] = []

    def flush_text() -> None:
        if text_lines:
            text = "\n".join(text_lines).strip()
            if text:
                blocks.append(("text", text, ""))
            text_lines.clear()

    index = 0
    while index < len(lines):
        fence = re.match(r"^\s*```\s*([\w+-]*)\s*$", lines[index])
        asciidoc_fence = lines[index].strip() == "----"
        if not fence and not asciidoc_fence:
            text_lines.append(lines[index])
            index += 1
            continue

        language = fence.group(1).lower() if fence else ""
        if asciidoc_fence and text_lines:
            source_match = re.match(r"^\s*\[source,([\w+-]+)\]\s*$", text_lines[-1], re.IGNORECASE)
            if source_match:
                language = source_match.group(1).lower()
                text_lines.pop()
        flush_text()
        index += 1
        code_lines: list[str] = []
        while index < len(lines) and not (
            re.match(r"^\s*```\s*$", lines[index]) if fence else lines[index].strip() == "----"
        ):
            code_lines.append(lines[index])
            index += 1
        if index < len(lines):
            index += 1
        blocks.append(("code", "\n".join(code_lines), language))

    flush_text()
    return blocks


def _extract_commands(code: str, language: str) -> list[str]:
    shell_block = bool(_COMMAND_LANGUAGE.fullmatch(language))
    commands: list[str] = []
    current: list[str] = []
    for raw_line in code.splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        prompt_match = re.match(r"^(?:\$\s+|PS\s+[^>]*>\s*|>\s+)", stripped, re.IGNORECASE)
        if prompt_match:
            stripped = stripped[prompt_match.end():]
        if current and (current[-1].rstrip().endswith(("\\", "`")) or line.startswith((" ", "\t"))):
            current.append(line)
            if not stripped.endswith(("\\", "`")):
                commands.append("\n".join(current).strip())
                current.clear()
            continue

        if current:
            commands.append("\n".join(current).strip())
            current.clear()
        if _COMMAND_START.match(stripped) or (shell_block and _INLINE_COMMAND.match(stripped)):
            current = [stripped]
            if not stripped.endswith(("\\", "`")):
                commands.append(stripped)
                current.clear()
    if current:
        commands.append("\n".join(current).strip())
    return commands


def _instruction_category(source_heading: str, content: str, command: bool) -> str | None:
    inferred = _content_category(content)
    heading = _heading_category(source_heading)
    if inferred:
        if command or heading is None or heading == "installation":
            return inferred
    return heading


def _extract_sections(content: str, suffix: str) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, str]]] = {key: [] for key, _ in SETUP_SECTIONS}
    for source_heading, body in _readme_sections(content, suffix):
        for block_type, block, language in _body_blocks(body):
            if block_type == "code":
                commands = _extract_commands(block, language)
                for command in commands:
                    category = _instruction_category(source_heading, command, command=True)
                    if category in grouped:
                        grouped[category].append({"kind": "command", "content": command, "source_section": source_heading})
                if not commands and block.strip():
                    category = "configuration" if language in {"env", "dotenv", "ini"} else _text_category(source_heading, block)
                    if category in grouped:
                        grouped[category].append(
                            {"kind": "text", "content": block.strip(), "source_section": source_heading}
                        )
                continue

            text = _clean_text(block)
            if not text:
                continue
            category = _text_category(source_heading, text)
            if category in grouped:
                grouped[category].append({"kind": "text", "content": text, "source_section": source_heading})

            for command in _extract_commands(block, ""):
                command_category = _instruction_category(source_heading, command, command=True)
                if command_category in grouped:
                    grouped[command_category].append(
                        {"kind": "command", "content": command, "source_section": source_heading}
                    )

            for inline_command in re.findall(r"`([^`]+)`", block):
                if _INLINE_COMMAND.match(inline_command.strip()):
                    command_category = _instruction_category(source_heading, inline_command.strip(), command=True)
                    if command_category in grouped:
                        grouped[command_category].append(
                            {"kind": "command", "content": inline_command.strip(), "source_section": source_heading}
                        )

    return [
        {"key": key, "title": title, "instructions": grouped[key]}
        for key, title in SETUP_SECTIONS
    ]


def extract_setup_guide(readme: dict[str, Any]) -> dict[str, Any]:
    name, readme_url, content = _decode_readme(readme)
    suffix = PurePosixPath(name).suffix.lower()
    return {
        "readme_name": name,
        "readme_url": readme_url,
        "sections": _extract_sections(content, suffix),
    }


async def get_repository_setup_guide(github_client: GitHubClient, repository_url: str) -> dict[str, Any]:
    try:
        owner, repository = parse_repository_url(repository_url)
    except RepositoryUrlError:
        raise

    repository_data = await github_client.get_repository(owner, repository)
    if repository_data.get("private") is True:
        raise SetupGuideError(403, "Setup guides are available for public repositories only.")

    try:
        readme = await github_client.get_readme(owner, repository)
    except GitHubAPIError as error:
        if error.status_code == 404:
            raise SetupGuideError(404, "This public repository does not have a README at its root.") from error
        raise

    extracted = extract_setup_guide(readme)
    return {
        "owner": owner,
        "repository": repository_data.get("name", repository),
        "repository_url": repository_data.get("html_url", f"https://github.com/{owner}/{repository}"),
        **extracted,
    }
