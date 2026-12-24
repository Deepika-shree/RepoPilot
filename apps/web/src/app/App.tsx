import { useState } from 'react'
import type { FormEvent } from 'react'
import { analyzeRepository } from '../lib/repositories'
import type { RepositoryDetails } from '../lib/repositories'
import { validatePublicRepositoryUrl } from '../lib/githubUrls'
import IssueFinder from '../features/IssueFinder'
import SetupGuide from '../features/SetupGuide'
import PullRequestPrep from '../features/PullRequestPrep'

type ViewState =
  | { status: 'empty' }
  | { status: 'loading' }
  | { status: 'success'; repository: RepositoryDetails }
  | { status: 'error'; message: string }

function formatCount(value: number): string {
  return new Intl.NumberFormat().format(value)
}

function formatDate(value: string): string {
  return new Intl.DateTimeFormat(undefined, {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(value))
}

function RepositoryResult({ repository }: { repository: RepositoryDetails }) {
  const details = [
    { label: 'Language', value: repository.language ?? 'Not specified' },
    { label: 'Stars', value: formatCount(repository.stars) },
    { label: 'Forks', value: formatCount(repository.forks) },
    { label: 'Open issues (incl. PRs)', value: formatCount(repository.open_issues) },
    { label: 'Created', value: formatDate(repository.created_at) },
  ]

  return (
    <section className="repository-result" aria-labelledby="repository-name">
      <div className="repository-heading">
        <div>
          <p className="repository-owner">{repository.owner}</p>
          <h2 id="repository-name">{repository.name}</h2>
        </div>
        <a className="repository-link" href={repository.url} target="_blank" rel="noreferrer">
          View on GitHub <span aria-hidden="true">↗</span>
        </a>
      </div>

      <p className="repository-description">
        {repository.description || 'This repository does not have a description.'}
      </p>

      <dl className="repository-details">
        {details.map(({ label, value }) => (
          <div className="detail-item" key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

function RepositoryAnalyzer() {
  const [url, setUrl] = useState('')
  const [view, setView] = useState<ViewState>({ status: 'empty' })
  const [validationError, setValidationError] = useState<string | null>(null)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const error = validatePublicRepositoryUrl(url)
    setValidationError(error)

    if (error) {
      setView({ status: 'empty' })
      return
    }

    setView({ status: 'loading' })
    try {
      const repository = await analyzeRepository(url.trim())
      setView({ status: 'success', repository })
    } catch (requestError) {
      setView({
        status: 'error',
        message: requestError instanceof Error ? requestError.message : 'The repository could not be analyzed.',
      })
    }
  }

  const isLoading = view.status === 'loading'

  return (
    <main className="page-shell">
      <header className="page-header">
        <p className="eyebrow">RepoPilot</p>
        <h1>Repository analyzer</h1>
        <p className="intro">Review the public details of a GitHub repository before you start contributing.</p>
      </header>

      <form className="repository-form" onSubmit={handleSubmit} noValidate>
        <label htmlFor="repository-url">GitHub repository URL</label>
        <div className="form-controls">
          <input
            id="repository-url"
            name="repository-url"
            type="url"
            inputMode="url"
            autoComplete="url"
            placeholder="https://github.com/owner/repository"
            value={url}
            onChange={(event) => {
              setUrl(event.target.value)
              if (validationError) setValidationError(null)
            }}
            aria-invalid={validationError ? 'true' : undefined}
            aria-describedby={validationError ? 'repository-url-error' : 'repository-url-help'}
            disabled={isLoading}
          />
          <button className="primary-button" type="submit" disabled={isLoading}>
            {isLoading ? 'Analyzing…' : 'Analyze repository'}
          </button>
        </div>
        {validationError ? (
          <p className="form-message form-message-error" id="repository-url-error" role="alert">
            {validationError}
          </p>
        ) : (
          <p className="form-message" id="repository-url-help">
            Enter the URL of a public repository.
          </p>
        )}
      </form>

      <div className="result-area" aria-live="polite" aria-busy={isLoading}>
        {view.status === 'empty' && (
          <p className="empty-state">Enter a repository URL to view its current GitHub details.</p>
        )}
        {view.status === 'loading' && <p className="loading-state">Loading repository details…</p>}
        {view.status === 'error' && (
          <p className="request-error" role="alert">{view.message}</p>
        )}
        {view.status === 'success' && <RepositoryResult repository={view.repository} />}
      </div>
    </main>
  )
}

type ActiveTool = 'repository' | 'issues' | 'setup' | 'pull-request'

export default function App() {
  const [activeTool, setActiveTool] = useState<ActiveTool>('repository')

  return (
    <>
      <nav className="tool-navigation" aria-label="RepoPilot tools">
        <button
          type="button"
          className={activeTool === 'repository' ? 'tool-navigation-item is-active' : 'tool-navigation-item'}
          aria-current={activeTool === 'repository' ? 'page' : undefined}
          onClick={() => setActiveTool('repository')}
        >
          Repository analyzer
        </button>
        <button
          type="button"
          className={activeTool === 'issues' ? 'tool-navigation-item is-active' : 'tool-navigation-item'}
          aria-current={activeTool === 'issues' ? 'page' : undefined}
          onClick={() => setActiveTool('issues')}
        >
          Beginner-friendly issues
        </button>
        <button
          type="button"
          className={activeTool === 'setup' ? 'tool-navigation-item is-active' : 'tool-navigation-item'}
          aria-current={activeTool === 'setup' ? 'page' : undefined}
          onClick={() => setActiveTool('setup')}
        >
          Setup guide
        </button>
        <button
          type="button"
          className={activeTool === 'pull-request' ? 'tool-navigation-item is-active' : 'tool-navigation-item'}
          aria-current={activeTool === 'pull-request' ? 'page' : undefined}
          onClick={() => setActiveTool('pull-request')}
        >
          PR preparation
        </button>
      </nav>
      {activeTool === 'repository' ? (
        <RepositoryAnalyzer />
      ) : activeTool === 'issues' ? (
        <IssueFinder />
      ) : (
        activeTool === 'setup' ? <SetupGuide /> : <PullRequestPrep />
      )}
    </>
  )
}
