import { useState } from 'react'
import type { FormEvent } from 'react'
import { searchBeginnerIssues } from '../lib/issues'
import type { BeginnerIssue, BeginnerIssueLabel } from '../lib/issues'

type SearchState =
  | { status: 'empty'; message: string }
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | {
      status: 'success'
      items: BeginnerIssue[]
      totalCount: number
      page: number
      hasMore: boolean
      loadingMore: boolean
      moreError?: string
    }

const labelOptions: { value: BeginnerIssueLabel; text: string }[] = [
  { value: 'good-first-issue', text: 'good first issue' },
  { value: 'help-wanted', text: 'help wanted' },
]

function formatUpdatedDate(value: string): string {
  return new Intl.DateTimeFormat(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    timeZone: 'UTC',
  }).format(new Date(value))
}

function IssueRow({ issue }: { issue: BeginnerIssue }) {
  return (
    <li className="issue-row">
      <div className="issue-context">
        <span>{issue.repository}</span>
        <span>Issue #{issue.number}</span>
        <span>Updated {formatUpdatedDate(issue.updated_at)}</span>
      </div>
      <h3>
        <a href={issue.url} target="_blank" rel="noreferrer">{issue.title}</a>
      </h3>
      <p className="issue-excerpt">{issue.excerpt || 'No description provided.'}</p>
      <p className="issue-labels">
        <span className="issue-labels-caption">Labels</span>
        {issue.labels.length > 0 ? (
          issue.labels.map((label, index) => (
            <span className="issue-label-chip" key={`${label}-${index}`}>{label}</span>
          ))
        ) : (
          <span className="issue-labels-caption">None</span>
        )}
      </p>
    </li>
  )
}

export default function IssueFinder() {
  const [labels, setLabels] = useState<BeginnerIssueLabel[]>([
    'good-first-issue',
    'help-wanted',
  ])
  const [language, setLanguage] = useState('')
  const [view, setView] = useState<SearchState>({
    status: 'empty',
    message: 'Choose one or both beginner issue labels, then search public repositories.',
  })

  function toggleLabel(label: BeginnerIssueLabel) {
    setLabels((selected) =>
      selected.includes(label)
        ? selected.filter((item) => item !== label)
        : [...selected, label],
    )
  }

  async function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (labels.length === 0) {
      setView({ status: 'error', message: 'Select good first issue, help wanted, or both before searching.' })
      return
    }
    setView({ status: 'loading' })
    try {
      const response = await searchBeginnerIssues(labels, language)
      if (response.items.length === 0) {
        setView({
          status: 'empty',
          message: 'No open issues matched these filters. Try another label or language.',
        })
        return
      }
      setView({
        status: 'success',
        items: response.items,
        totalCount: response.total_count,
        page: response.page,
        hasMore: response.has_more,
        loadingMore: false,
      })
    } catch (error) {
      setView({
        status: 'error',
        message: error instanceof Error ? error.message : 'Issue search could not be completed.',
      })
    }
  }

  async function handleLoadMore() {
    if (view.status !== 'success' || view.loadingMore || !view.hasMore) return
    const currentView = view
    setView({ ...currentView, loadingMore: true, moreError: undefined })

    try {
      const response = await searchBeginnerIssues(labels, language, currentView.page + 1)
      const mergedItems = new Map(
        [...currentView.items, ...response.items].map((issue) => [issue.url, issue]),
      )
      setView({
        status: 'success',
        items: [...mergedItems.values()],
        totalCount: response.total_count,
        page: response.page,
        hasMore: response.has_more,
        loadingMore: false,
      })
    } catch (error) {
      setView({
        ...currentView,
        loadingMore: false,
        moreError: error instanceof Error ? error.message : 'Could not load more issues.',
      })
    }
  }

  const isLoading = view.status === 'loading'

  return (
    <main id="main-content" className="page-shell feature-page" tabIndex={-1}>
      <header className="page-header">
        <p className="eyebrow">02 / Issue discovery</p>
        <h1>Beginner-friendly issues</h1>
        <p className="intro">Find open issues labeled for contributors getting started across public GitHub repositories.</p>
      </header>

      <form className="issue-search-form" onSubmit={handleSearch}>
        <fieldset className="issue-label-filter">
          <legend>Beginner labels</legend>
          {labelOptions.map((option) => (
            <label className="checkbox-label" key={option.value}>
              <input
                type="checkbox"
                checked={labels.includes(option.value)}
                onChange={() => {
                  toggleLabel(option.value)
                  setView({ status: 'empty', message: 'Filters changed. Search again to update the results.' })
                }}
                disabled={isLoading || (view.status === 'success' && view.loadingMore)}
              />
              {option.text}
            </label>
          ))}
        </fieldset>

        <div className="issue-filter-actions">
          <div className="language-filter">
            <label htmlFor="issue-language">Programming language</label>
            <input
              id="issue-language"
              name="language"
              type="text"
              maxLength={50}
              placeholder="Any language"
              value={language}
              onChange={(event) => {
                setLanguage(event.target.value)
                setView({ status: 'empty', message: 'Filters changed. Search again to update the results.' })
              }}
              disabled={isLoading || (view.status === 'success' && view.loadingMore)}
            />
          </div>
          <button
            className="primary-button"
            type="submit"
            disabled={isLoading || (view.status === 'success' && view.loadingMore)}
          >
            {isLoading ? 'Searching…' : 'Find issues'}
          </button>
        </div>
        <p className="form-message">Results are sorted by most recently updated.</p>
      </form>

      <section
        className="issue-results"
        aria-label="Beginner-friendly issue results"
        aria-live="polite"
        aria-busy={isLoading}
      >
        {view.status === 'empty' && <p className="empty-state">{view.message}</p>}
        {view.status === 'loading' && <p className="loading-state">Searching public GitHub issues…</p>}
        {view.status === 'error' && <p className="request-error" role="alert">{view.message}</p>}
        {view.status === 'success' && (
          <>
            <p className="issue-result-count">
              Showing {view.items.length} of {view.totalCount.toLocaleString()} matching issues
            </p>
            <ol className="issue-list">
              {view.items.map((issue) => (
                <IssueRow key={issue.url} issue={issue} />
              ))}
            </ol>
            {view.moreError && <p className="request-error" role="alert">{view.moreError}</p>}
            {view.hasMore && (
              <button
                className="primary-button load-more-button"
                type="button"
                onClick={handleLoadMore}
                disabled={view.loadingMore}
              >
                {view.loadingMore ? 'Loading…' : 'Load more issues'}
              </button>
            )}
          </>
        )}
      </section>
    </main>
  )
}
