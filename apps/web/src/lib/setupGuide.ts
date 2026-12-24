export type SetupInstruction = {
  kind: 'text' | 'command'
  content: string
  source_section: string
}

export interface SetupGuideSection {
  key: 'prerequisites' | 'installation' | 'configuration' | 'running' | 'testing'
  title: string
  instructions: SetupInstruction[]
}

export interface RepositorySetupGuide {
  owner: string
  repository: string
  repository_url: string
  readme_name: string
  readme_url: string
  sections: SetupGuideSection[]
}

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

export async function getRepositorySetupGuide(url: string): Promise<RepositorySetupGuide> {
  const response = await fetch(
    `${apiBaseUrl}/api/repositories/setup-guide?url=${encodeURIComponent(url)}`,
  )
  if (!response.ok) {
    const body: { detail?: string } = await response.json().catch(() => ({}))
    throw new Error(body.detail || `Setup guide request failed (HTTP ${response.status}).`)
  }
  return (await response.json()) as RepositorySetupGuide
}
