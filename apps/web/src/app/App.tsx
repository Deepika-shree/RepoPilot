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

type ActiveTool = 'repository' | 'issues' | 'setup' | 'pull-request'

const toolNavigation: { id: ActiveTool; label: string; number: string }[] = [
  { id: 'repository', label: 'Repository analyzer', number: '01' },
  { id: 'issues', label: 'Issue finder', number: '02' },
  { id: 'setup', label: 'Setup guide', number: '03' },
  { id: 'pull-request', label: 'PR preparation', number: '04' },
]

const workflowSteps: {
  number: string
  title: string
  description: string
  tool: ActiveTool
}[] = [
  {
    number: '01',
    title: 'Analyze a repository',
    description: 'Get the project context before choosing where to contribute.',
    tool: 'repository',
  },
  {
    number: '02',
    title: 'Discover an issue',
    description: 'Browse open issues marked for new contributors.',
    tool: 'issues',
  },
  {
    number: '03',
    title: 'Understand the setup',
    description: 'Review prerequisites and commands documented in the README.',
    tool: 'setup',
  },
  {
    number: '04',
    title: 'Prepare a pull request',
    description: 'Use issue context to shape an editable draft and checklist.',
    tool: 'pull-request',
  },
]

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
          View on GitHub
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

function RepositoryAnalyzer({ onSelectTool }: { onSelectTool: (tool: ActiveTool) => void }) {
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
        message: requestError instanceof Error
          ? requestError.message
          : 'The repository could not be analyzed.',
      })
    }
  }

  const isLoading = view.status === 'loading'

  return (
    <main id="main-content" className="analyzer-page" tabIndex={-1}>
      <section className="home-hero" aria-labelledby="home-title">
        <div className="home-hero-inner">
          <header className="page-header">
            <p className="hero-kicker">A workspace for your first open-source contribution</p>
            <h1 id="home-title">Find your way into open source.</h1>
            <p className="home-hero-lead">
              Explore a repository, find a useful first issue, understand the setup, and prepare a thoughtful pull request.
            </p>
          </header>

          <form className="repository-form hero-search-panel" onSubmit={handleSubmit} noValidate>
            <div className="hero-panel-heading">
              <span className="hero-step-number">01</span>
              <div>
                <p className="hero-panel-kicker">Start with a repository</p>
                <h2>Get to know the project</h2>
              </div>
            </div>
            <label htmlFor="repository-url">Public GitHub repository URL</label>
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
                {isLoading ? 'Analyzing...' : 'Analyze repository'}
              </button>
            </div>
            {validationError ? (
              <p className="form-message form-message-error" id="repository-url-error" role="alert">
                {validationError}
              </p>
            ) : (
              <p className="form-message" id="repository-url-help">
                Enter a public repository URL to see its current GitHub details.
              </p>
            )}
          </form>
        </div>
      </section>

      <section className="workflow-section" aria-labelledby="workflow-heading">
        <div className="workflow-inner">
          <header className="workflow-heading">
            <p className="eyebrow">From first look to first pull request</p>
            <h2 id="workflow-heading">Four useful steps. One place to start.</h2>
          </header>
          <ol className="workflow-list">
            {workflowSteps.map((step) => (
              <li key={step.number}>
                <span className="workflow-number">{step.number}</span>
                <h3>{step.title}</h3>
                <p>{step.description}</p>
                <button
                  type="button"
                  className="text-action"
                  onClick={() => onSelectTool(step.tool)}
                >
                  Open tool
                </button>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="analysis-section" aria-labelledby="analysis-heading">
        <div className="analysis-inner">
          <header className="section-heading-row">
            <div>
              <p className="eyebrow">Repository overview</p>
              <h2 id="analysis-heading">A clear starting point</h2>
            </div>
            <p className="section-heading-note">
              Repository information is retrieved directly from GitHub.
            </p>
          </header>
          <div className="result-area" aria-live="polite" aria-busy={isLoading}>
            {view.status === 'empty' && (
              <div className="empty-state">
                <span className="empty-state-index">Repository snapshot</span>
                <p>
                  Enter a public repository URL above to see its description, language, activity counts, and creation date.
                </p>
              </div>
            )}
            {view.status === 'loading' && (
              <p className="loading-state">Loading repository details...</p>
            )}
            {view.status === 'error' && (
              <p className="request-error" role="alert">{view.message}</p>
            )}
            {view.status === 'success' && <RepositoryResult repository={view.repository} />}
          </div>
        </div>
      </section>
    </main>
  )
}

export default function App() {
  const [activeTool, setActiveTool] = useState<ActiveTool>('repository')

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">Skip to content</a>
      <header className="app-header">
        <div className="app-header-inner">
          <a className="brand-lockup" href="#main-content" aria-label="RepoPilot home">
            <svg className="brand-mark" viewBox="0 0 32 32" aria-hidden="true">
              <path d="M10 7v12c0 3 2 5 5 5h8M10 12h8c3 0 5 2 5 5v7" />
              <circle cx="10" cy="7" r="2" />
              <circle cx="10" cy="12" r="2" />
              <circle cx="23" cy="24" r="2" />
            </svg>
            <span className="brand-name">RepoPilot</span>
          </a>
          <nav className="tool-navigation" aria-label="RepoPilot tools">
            {toolNavigation.map((tool) => (
              <button
                key={tool.id}
                type="button"
                className={activeTool === tool.id
                  ? 'tool-navigation-item is-active'
                  : 'tool-navigation-item'}
                aria-current={activeTool === tool.id ? 'page' : undefined}
                onClick={() => setActiveTool(tool.id)}
              >
                <span className="navigation-number">{tool.number}</span>
                {tool.label}
              </button>
            ))}
          </nav>
        </div>
      </header>

      {activeTool === 'repository' ? (
        <RepositoryAnalyzer onSelectTool={setActiveTool} />
      ) : activeTool === 'issues' ? (
        <IssueFinder />
      ) : activeTool === 'setup' ? (
        <SetupGuide />
      ) : (
        <PullRequestPrep />
      )}

      <footer className="app-footer">
        <div className="app-footer-inner">
          <div className="footer-brand-copy">
            <span className="footer-wordmark">RepoPilot</span>
            <p>Tools for your next open-source contribution.</p>
          </div>
          <nav className="footer-tools" aria-label="RepoPilot tools footer">
            {toolNavigation.map((tool) => (
              <button key={tool.id} type="button" onClick={() => setActiveTool(tool.id)}>
                {tool.label}
              </button>
            ))}
          </nav>
        </div>
      </footer>
    </div>
  )
}
