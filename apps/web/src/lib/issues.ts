export type BeginnerIssueLabel = 'good-first-issue' | 'help-wanted'

export interface BeginnerIssue {
  title: string
  repository: string
  number: number
  labels: string[]
  excerpt: string
  updated_at: string
  url: string
}

export interface IssueSearchPage {
  items: BeginnerIssue[]
  total_count: number
  page: number
  per_page: number
  has_more: boolean
}

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

export async function searchBeginnerIssues(
  labels: BeginnerIssueLabel[],
  language: string,
  page = 1,
): Promise<IssueSearchPage> {
  const params = new URLSearchParams({ page: String(page) })
  labels.forEach((label) => params.append('labels', label))
  if (language.trim()) params.set('language', language.trim())

  const response = await fetch(`${apiBaseUrl}/api/issues/search?${params}`)
  if (!response.ok) {
    const body: { detail?: string | { msg?: string }[] } = await response.json().catch(() => ({}))
    const detail = typeof body.detail === 'string' ? body.detail : body.detail?.[0]?.msg
    throw new Error(detail || `Issue search failed (HTTP ${response.status}).`)
  }

  return (await response.json()) as IssueSearchPage
}
