export interface PullRequestIssueContext {
  title: string
  number: number
  repository: string
  description: string
  labels: string[]
  url: string
}

export interface PullRequestPreparation {
  issue: PullRequestIssueContext
  draft_description: string
}

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

export type PullRequestIssueSelection =
  | { issueUrl: string }
  | { repositoryUrl: string; issueNumber: number }

export async function preparePullRequest(selection: PullRequestIssueSelection): Promise<PullRequestPreparation> {
  const params = new URLSearchParams()
  if ('issueUrl' in selection) {
    params.set('issue_url', selection.issueUrl)
  } else {
    params.set('repository_url', selection.repositoryUrl)
    params.set('issue_number', String(selection.issueNumber))
  }

  const response = await fetch(`${apiBaseUrl}/api/pull-request-prep/issue?${params}`)
  if (!response.ok) {
    const body: { detail?: string } = await response.json().catch(() => ({}))
    throw new Error(body.detail || `Issue request failed (HTTP ${response.status}).`)
  }
  return (await response.json()) as PullRequestPreparation
}

export const readinessChecklist = [
  { key: 'conventions', label: 'Code follows the repository conventions.' },
  { key: 'focused', label: 'Changes are focused and relevant to the issue.' },
  { key: 'tests-updated', label: 'Tests have been added or updated where appropriate.' },
  { key: 'tests-run', label: 'Tests have actually been run.' },
  { key: 'documentation', label: 'Documentation is updated where necessary.' },
  { key: 'secrets', label: 'No secrets or credentials are committed.' },
  { key: 'description', label: 'The pull request description is complete.' },
  { key: 'issue-linked', label: 'The related issue is linked.' },
] as const
