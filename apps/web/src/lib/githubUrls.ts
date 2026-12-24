function isPublicGithubUrl(url: URL): boolean {
  return (
    url.protocol === 'https:' &&
    ['github.com', 'www.github.com'].includes(url.hostname.toLowerCase()) &&
    !url.port &&
    !url.username &&
    !url.password &&
    !url.search &&
    !url.hash
  )
}

export function validatePublicRepositoryUrl(value: string): string | null {
  try {
    const url = new URL(value.trim())
    const pathMatch = url.pathname.match(/^\/([^/]+)\/([^/]+)\/?$/)

    if (
      !isPublicGithubUrl(url) ||
      !pathMatch ||
      !pathMatch.slice(1).every((part) => /^[A-Za-z0-9_.-]+$/.test(part))
    ) {
      return 'Enter a repository URL in the format https://github.com/owner/repository.'
    }

    return null
  } catch {
    return 'Enter a valid public GitHub repository URL.'
  }
}

export function validatePublicIssueUrl(value: string): string | null {
  try {
    const url = new URL(value.trim())
    if (!isPublicGithubUrl(url)) {
      return 'Enter a valid public GitHub issue URL.'
    }
    if (/^\/[^/]+\/[^/]+\/(?:pull|pulls)\/[1-9][0-9]*\/?$/i.test(url.pathname)) {
      return 'That URL is a pull request. Enter a GitHub issue URL instead.'
    }
    if (!/^\/[^/]+\/[^/]+\/issues\/[1-9][0-9]*\/?$/.test(url.pathname)) {
      return 'Enter an issue URL in the format https://github.com/owner/repository/issues/123.'
    }
    return null
  } catch {
    return 'Enter a valid public GitHub issue URL.'
  }
}
