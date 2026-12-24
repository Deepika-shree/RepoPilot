import { useState } from 'react'
import type { FormEvent } from 'react'
import { validatePublicIssueUrl, validatePublicRepositoryUrl } from '../lib/githubUrls'
import { preparePullRequest, readinessChecklist } from '../lib/pullRequestPrep'
import type { PullRequestIssueContext, PullRequestPreparation } from '../lib/pullRequestPrep'

type SelectionMode = 'issue-url' | 'repository-number'
type PrepState =
  | { status: 'empty' }
  | { status: 'loading' }
  | { status: 'success'; issue: PullRequestIssueContext }
  | { status: 'error'; message: string }

const readinessGroups = [
  { title: 'Code and scope', keys: ['conventions', 'focused'] },
  { title: 'Testing', keys: ['tests-updated', 'tests-run'] },
  { title: 'Review and submission', keys: ['documentation', 'secrets', 'description', 'issue-linked'] },
] as const

function formatDraft(request: PullRequestPreparation): string {
  return request.draft_description
}

function IssueSummary({ issue }: { issue: PullRequestIssueContext }) {
  return (
    <section className="prep-issue-summary" aria-labelledby="prep-issue-title">
      <div className="prep-issue-heading">
        <div>
          <p className="repository-owner">{issue.repository} · Issue #{issue.number}</p>
          <h3 id="prep-issue-title">{issue.title}</h3>
        </div>
        <a className="repository-link" href={issue.url} target="_blank" rel="noreferrer">Open original issue</a>
      </div>
      <p className="prep-issue-description">{issue.description || 'This issue has no description.'}</p>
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
    </section>
  )
}

export default function PullRequestPrep() {
  const [mode, setMode] = useState<SelectionMode>('issue-url')
  const [issueUrl, setIssueUrl] = useState('')
  const [repositoryUrl, setRepositoryUrl] = useState('')
  const [issueNumber, setIssueNumber] = useState('')
  const [validationError, setValidationError] = useState<string | null>(null)
  const [view, setView] = useState<PrepState>({ status: 'empty' })
  const [draft, setDraft] = useState('')
  const [copyStatus, setCopyStatus] = useState<'ready' | 'copied' | 'failed'>('ready')
  const [checkedItems, setCheckedItems] = useState<Record<string, boolean>>({})

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const error = mode === 'issue-url'
      ? validatePublicIssueUrl(issueUrl)
      : validatePublicRepositoryUrl(repositoryUrl) || (!/^[1-9][0-9]*$/.test(issueNumber) ? 'Enter a positive issue number.' : null)
    setValidationError(error)
    if (error) {
      setView({ status: 'empty' })
      return
    }

    setView({ status: 'loading' })
    try {
      const result = mode === 'issue-url'
        ? await preparePullRequest({ issueUrl: issueUrl.trim() })
        : await preparePullRequest({ repositoryUrl: repositoryUrl.trim(), issueNumber: Number(issueNumber) })
      setView({ status: 'success', issue: result.issue })
      setDraft(formatDraft(result))
      setCopyStatus('ready')
      setCheckedItems({})
    } catch (error) {
      setView({
        status: 'error',
        message: error instanceof Error ? error.message : 'The issue could not be retrieved.',
      })
    }
  }

  async function copyDraft() {
    try {
      await navigator.clipboard.writeText(draft)
      setCopyStatus('copied')
    } catch {
      setCopyStatus('failed')
    }
  }

  function toggleChecklistItem(key: string) {
    setCheckedItems((current) => ({ ...current, [key]: !current[key] }))
  }

  const isLoading = view.status === 'loading'
  const completedCount = readinessChecklist.filter((item) => checkedItems[item.key]).length
  const progress = Math.round((completedCount / readinessChecklist.length) * 100)

  return (
    <main id="main-content" className="page-shell feature-page" tabIndex={-1}>
      <header className="page-header">
        <p className="eyebrow">04 / Pull request</p>
        <h1>Pull request preparation</h1>
        <p className="intro">Use an issue as context for an editable pull request description and a contributor checklist.</p>
      </header>

      <section className="prep-step" aria-labelledby="select-issue-heading">
        <h2 id="select-issue-heading">1. Select an issue</h2>
        <form className="prep-selection-form" onSubmit={handleSubmit} noValidate>
          <fieldset className="selection-mode">
            <legend>Issue details</legend>
            <label className="checkbox-label">
              <input type="radio" name="issue-selection-mode" checked={mode === 'issue-url'} onChange={() => setMode('issue-url')} disabled={isLoading} />
              Issue URL
            </label>
            <label className="checkbox-label">
              <input type="radio" name="issue-selection-mode" checked={mode === 'repository-number'} onChange={() => setMode('repository-number')} disabled={isLoading} />
              Repository URL and issue number
            </label>
          </fieldset>

          {mode === 'issue-url' ? (
            <div className="prep-input-field">
              <label htmlFor="prep-issue-url">Public GitHub issue URL</label>
              <input
                id="prep-issue-url"
                type="url"
                inputMode="url"
                autoComplete="url"
                placeholder="https://github.com/owner/repository/issues/123"
                value={issueUrl}
                onChange={(event) => {
                  setIssueUrl(event.target.value)
                  setValidationError(null)
                }}
                aria-invalid={validationError ? 'true' : undefined}
                disabled={isLoading}
              />
            </div>
          ) : (
            <div className="prep-repository-fields">
              <div className="prep-input-field">
                <label htmlFor="prep-repository-url">Public GitHub repository URL</label>
                <input
                  id="prep-repository-url"
                  type="url"
                  inputMode="url"
                  autoComplete="url"
                  placeholder="https://github.com/owner/repository"
                  value={repositoryUrl}
                  onChange={(event) => {
                    setRepositoryUrl(event.target.value)
                    setValidationError(null)
                  }}
                  aria-invalid={validationError ? 'true' : undefined}
                  disabled={isLoading}
                />
              </div>
              <div className="prep-input-field prep-number-field">
                <label htmlFor="prep-issue-number">Issue number</label>
                <input
                  id="prep-issue-number"
                  type="number"
                  min="1"
                  step="1"
                  value={issueNumber}
                  onChange={(event) => {
                    setIssueNumber(event.target.value)
                    setValidationError(null)
                  }}
                  aria-invalid={validationError ? 'true' : undefined}
                  disabled={isLoading}
                />
              </div>
            </div>
          )}

          {validationError && <p className="form-message form-message-error" role="alert">{validationError}</p>}
          <button className="primary-button" type="submit" disabled={isLoading}>
            {isLoading ? 'Loading issue…' : 'Load issue'}
          </button>
        </form>
      </section>

      {view.status === 'empty' && <p className="empty-state prep-empty-state">Enter an issue to prepare a pull request draft.</p>}
      {view.status === 'loading' && <p className="loading-state prep-empty-state">Retrieving issue details from GitHub…</p>}
      {view.status === 'error' && <p className="request-error prep-empty-state" role="alert">{view.message}</p>}

      {view.status === 'success' && (
        <>
          <section className="prep-step" aria-labelledby="review-issue-heading">
            <h2 id="review-issue-heading">2. Review the issue</h2>
            <IssueSummary issue={view.issue} />
          </section>

          <section className="prep-step" aria-labelledby="description-heading">
            <div className="prep-section-heading">
              <div>
                <h2 id="description-heading">3. Pull request description</h2>
                <p className="prep-help">Edit every placeholder to reflect your actual changes and tests.</p>
              </div>
              <button className="secondary-button" type="button" onClick={copyDraft}>
                {copyStatus === 'copied' ? 'Copied' : copyStatus === 'failed' ? 'Copy unavailable' : 'Copy description'}
              </button>
            </div>
            <p className="prep-help">
              The issue link is included without a closing keyword. Add <code>Closes #{view.issue.number}</code> only if this pull request should close the issue in its target repository.
            </p>
            <label className="visually-hidden" htmlFor="pull-request-description">Editable pull request description</label>
            <textarea
              id="pull-request-description"
              className="pr-description-editor"
              value={draft}
              onChange={(event) => {
                setDraft(event.target.value)
                setCopyStatus('ready')
              }}
              spellCheck={false}
            />
          </section>

          <section className="prep-step" aria-labelledby="readiness-heading">
            <h2 id="readiness-heading">4. PR readiness checklist</h2>
            <p className="prep-help">Progress reflects only the items you select. It does not verify the code or repository.</p>
            <div className="checklist-progress">
              <progress value={completedCount} max={readinessChecklist.length} aria-label="Selected checklist items" />
              <span>{completedCount} of {readinessChecklist.length} selected ({progress}%)</span>
            </div>
            <div className="readiness-groups">
              {readinessGroups.map((group) => (
                <section className="readiness-group" key={group.title} aria-label={group.title}>
                  <h3>{group.title}</h3>
                  <ul className="readiness-list">
                    {group.keys.map((key) => {
                      const item = readinessChecklist.find((checklistItem) => checklistItem.key === key)
                      if (!item) return null
                      return (
                        <li key={item.key}>
                          <label className="checkbox-label">
                            <input
                              type="checkbox"
                              checked={Boolean(checkedItems[item.key])}
                              onChange={() => toggleChecklistItem(item.key)}
                            />
                            {item.label}
                          </label>
                        </li>
                      )
                    })}
                  </ul>
                </section>
              ))}
            </div>
          </section>
        </>
      )}
    </main>
  )
}
