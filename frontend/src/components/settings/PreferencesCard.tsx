import { useState } from 'react'
import { PAGE_SIZE } from '../../utils/customerQuery'
import { PAGE_SIZE_OPTIONS, clearBrowserData, savePageSizePreference, storedKeys } from '../../utils/preferences'
import Card from '../Card'

export default function PreferencesCard() {
  const [choice, setChoice] = useState<number>(PAGE_SIZE)
  const [message, setMessage] = useState<string | null>(null)
  const [needsReload, setNeedsReload] = useState(false)
  const [confirming, setConfirming] = useState(false)
  const [savedItems, setSavedItems] = useState(() => storedKeys().length)

  function save() {
    if (savePageSizePreference(choice)) {
      setMessage(`Saved. Lists will show ${choice} rows per page once the app reloads.`)
      setNeedsReload(choice !== PAGE_SIZE)
      setSavedItems(storedKeys().length)
    } else {
      setMessage('Your browser did not allow saving (private mode or blocked storage), so the choice was not kept.')
      setNeedsReload(false)
    }
  }

  function clear() {
    const removed = clearBrowserData()
    setConfirming(false)
    setSavedItems(storedKeys().length)
    setMessage(
      removed > 0
        ? `Removed ${removed} saved item${removed === 1 ? '' : 's'}. Defaults apply after the app reloads.`
        : 'Nothing was saved in this browser.',
    )
    setNeedsReload(removed > 0)
  }

  return (
    <Card
      title="Preferences"
      subtitle="Kept in this browser only. Nothing here is sent to the server, and other people and devices are not affected."
    >
      <div className="space-y-5">
        <div className="max-w-xs">
          <label htmlFor="page-size" className="block text-xs font-medium text-slate-600">
            Rows per page in lists
          </label>
          <select
            id="page-size"
            value={choice}
            onChange={(event) => setChoice(Number(event.target.value))}
            className="mt-1 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {PAGE_SIZE_OPTIONS.map((size) => (
              <option key={size} value={size}>
                {size}
              </option>
            ))}
          </select>
          <p className="mt-1 text-xs text-slate-500">Currently in use: {PAGE_SIZE}. Applies to every list in the app.</p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={save}
            className="rounded-md bg-brand px-4 py-2 text-sm font-medium text-white hover:opacity-90"
          >
            Save
          </button>
          {needsReload ? (
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="rounded-md border border-slate-300 px-4 py-2 text-sm text-slate-700 hover:bg-slate-50"
            >
              Reload now
            </button>
          ) : null}
        </div>
        {message ? (
          <p role="status" className="text-sm text-slate-700">
            {message}
          </p>
        ) : null}

        <div className="border-t border-slate-100 pt-4">
          <p className="text-sm text-slate-700">
            This app has saved {savedItems} item{savedItems === 1 ? '' : 's'} in this browser.
          </p>
          {confirming ? (
            <div role="alertdialog" aria-label="Confirm clearing saved data" className="mt-2 flex flex-wrap items-center gap-3">
              <span className="text-sm text-slate-700">Remove everything this app saved in this browser?</span>
              <button
                type="button"
                onClick={clear}
                className="rounded-md bg-danger px-3 py-1.5 text-xs font-medium text-white hover:opacity-90"
              >
                Yes, remove it
              </button>
              <button
                type="button"
                onClick={() => setConfirming(false)}
                className="rounded-md border border-slate-300 px-3 py-1.5 text-xs text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
            </div>
          ) : (
            <button
              type="button"
              onClick={() => setConfirming(true)}
              disabled={savedItems === 0}
              className="mt-2 rounded-md border border-slate-300 px-3 py-1.5 text-xs text-slate-700 hover:bg-slate-50 disabled:opacity-40"
            >
              Clear saved data
            </button>
          )}
        </div>
      </div>
    </Card>
  )
}
