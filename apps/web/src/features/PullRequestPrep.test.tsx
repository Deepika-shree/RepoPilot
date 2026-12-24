import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import PullRequestPrep from './PullRequestPrep'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

describe('PullRequestPrep', () => {
  it('loads an issue, keeps the draft editable, copies it, and reflects only selected checklist items', async () => {
    const draft = [
      '## Summary',
      '[Describe the change you made for issue #73: Improve command-line error output.]',
      '',
      '## Related issue',
      '#73 — https://github.com/example/project/issues/73',
      '',
      '## Testing performed',
      '[List only the tests you actually ran, or state that testing was not performed.]',
    ].join('\n')
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        issue: {
          title: 'Improve command-line error output',
          number: 73,
          repository: 'example/project',
          description: 'Configuration errors need a clearer message.',
          labels: ['good first issue'],
          url: 'https://github.com/example/project/issues/73',
        },
        draft_description: draft,
      }),
    })
    vi.stubGlobal('fetch', fetchMock)

    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText },
    })

    render(<PullRequestPrep />)
    fireEvent.change(screen.getByLabelText('Public GitHub issue URL'), {
      target: { value: 'https://github.com/example/project/issues/73' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Load issue' }))

    const editor = await screen.findByRole('textbox', { name: 'Editable pull request description' })
    expect((editor as HTMLTextAreaElement).value).toBe(draft)
    expect(screen.getByText('Configuration errors need a clearer message.')).toBeTruthy()
    expect(screen.getByText(/Progress reflects only the items you select/)).toBeTruthy()
    expect(screen.getByText('0 of 8 selected (0%)')).toBeTruthy()

    fireEvent.change(editor, { target: { value: `${draft}\nEdited by contributor.` } })
    fireEvent.click(screen.getByRole('button', { name: 'Copy description' }))
    await waitFor(() => expect(writeText).toHaveBeenCalledWith(`${draft}\nEdited by contributor.`))

    fireEvent.click(screen.getByLabelText('Code follows the repository conventions.'))
    expect(screen.getByText('1 of 8 selected (13%)')).toBeTruthy()
    fireEvent.click(screen.getByLabelText('Tests have actually been run.'))
    expect(screen.getByText('2 of 8 selected (25%)')).toBeTruthy()
  })
})
