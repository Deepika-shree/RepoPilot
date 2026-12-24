import { useState } from 'react'
import type { FormEvent } from 'react'
import { validatePublicRepositoryUrl } from '../lib/githubUrls'
import { getRepositorySetupGuide } from '../lib/setupGuide'
import type { RepositorySetupGuide, SetupInstruction } from '../lib/setupGuide'

type GuideState =
  | { status: 'empty' }
  | { status: 'loading' }
  | { status: 'success'; guide: RepositorySetupGuide }
  | { status: 'error'; message: string }

function CopyCommandButton({ command }: { command: string }) {
  const [status, setStatus] = useState<'ready' | 'copied' | 'failed'>('ready')

  async function copyCommand() {
    try {
      await navigator.clipboard.writeText(command)
      setStatus('copied')
    } catch {
      setStatus('failed')
    }
  }

  const text = status === 'copied' ? 'Copied' : status === 'failed' ? 'Copy unavailable' : 'Copy command'
  return (
    <button className="copy-command-button" type="button" onClick={copyCommand}>
      {text}
    </button>
  )
}

function Instruction({ instruction }: { instruction: SetupInstruction }) {
  return (
    <li className="setup-instruction">
      {instruction.kind === 'command' ? (
        <div className="setup-command">
          <pre><code>{instruction.content}</code></pre>
          <CopyCommandButton command={instruction.content} />
        </div>
      ) : (
        <p className="setup-instruction-text">{instruction.content}</p>
      )}
      <p className="setup-source">Source: README section “{instruction.source_section}”</p>
    </li>
  )
}

function GuideResult({ guide }: { guide: RepositorySetupGuide }) {
  return (
    <section className="setup-guide-result" aria-labelledby="setup-repository-name">
      <header className="setup-guide-heading">
        <div>
          <p className="repository-owner">{guide.owner}</p>
          <h2 id="setup-repository-name">{guide.repository}</h2>
        </div>
        <a className="repository-link" href={guide.readme_url} target="_blank" rel="noreferrer">
          Open original README
        </a>
      </header>
      <p className="setup-extraction-note">
        Extraction note: instructions and commands below come from {guide.readme_name}. Commands are shown in README order within each section.
      </p>
      <div className="setup-sections">
        {guide.sections.map((section) => (
          <section className="setup-section" key={section.key} aria-labelledby={`setup-${section.key}`}>
            <h3 id={`setup-${section.key}`}>{section.title}</h3>
            {section.instructions.length === 0 ? (
              <p className="setup-not-specified">Not specified in the README.</p>
            ) : (
              <ol className="setup-instruction-list">
                {section.instructions.map((instruction, index) => (
                  <Instruction key={`${section.key}-${index}`} instruction={instruction} />
                ))}
              </ol>
            )}
          </section>
        ))}
      </div>
    </section>
  )
}

export default function SetupGuide() {
  const [url, setUrl] = useState('')
  const [validationError, setValidationError] = useState<string | null>(null)
  const [view, setView] = useState<GuideState>({ status: 'empty' })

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
      const guide = await getRepositorySetupGuide(url.trim())
      setView({ status: 'success', guide })
    } catch (requestError) {
      setView({
        status: 'error',
        message: requestError instanceof Error ? requestError.message : 'The README could not be analyzed.',
      })
    }
  }

  const isLoading = view.status === 'loading'

  return (
    <main id="main-content" className="page-shell feature-page" tabIndex={-1}>
      <header className="page-header">
        <p className="eyebrow">03 / Repository setup</p>
        <h1>Repository setup guide</h1>
        <p className="intro">Review setup instructions documented in a public GitHub repository README.</p>
      </header>

      <form className="repository-form" onSubmit={handleSubmit} noValidate>
        <label htmlFor="setup-repository-url">GitHub repository URL</label>
        <div className="form-controls">
          <input
            id="setup-repository-url"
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
            aria-describedby={validationError ? 'setup-url-error' : 'setup-url-help'}
            disabled={isLoading}
          />
          <button className="primary-button" type="submit" disabled={isLoading}>
            {isLoading ? 'Reading README…' : 'Build setup guide'}
          </button>
        </div>
        {validationError ? (
          <p className="form-message form-message-error" id="setup-url-error" role="alert">{validationError}</p>
        ) : (
          <p className="form-message" id="setup-url-help">Enter a public repository URL.</p>
        )}
      </form>

      <div className="result-area" aria-live="polite" aria-busy={isLoading}>
        {view.status === 'empty' && <p className="empty-state">Enter a repository URL to extract its documented setup steps.</p>}
        {view.status === 'loading' && <p className="loading-state">Reading and organizing README instructions…</p>}
        {view.status === 'error' && <p className="request-error" role="alert">{view.message}</p>}
        {view.status === 'success' && <GuideResult guide={view.guide} />}
      </div>
    </main>
  )
}
