export interface RepositoryDetails {
  name: string
  owner: string
  description: string | null
  language: string | null
  stars: number
  forks: number
  open_issues: number
  created_at: string
  url: string
}

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

export async function analyzeRepository(url: string): Promise<RepositoryDetails> {
  const response = await fetch(
    `${apiBaseUrl}/api/repositories/analyze?url=${encodeURIComponent(url)}`,
  )

  if (!response.ok) {
    const body: { detail?: string } = await response.json().catch(() => ({}))
    throw new Error(body.detail || `Repository analysis failed (HTTP ${response.status}).`)
  }

  return (await response.json()) as RepositoryDetails
}
