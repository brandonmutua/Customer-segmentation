// Preferences kept in this browser only. Nothing here is sent to the server.
// Reads and writes never throw: a browser that blocks storage simply gets the defaults.

const PREFIX = 'cvi.'
const PAGE_SIZE_KEY = `${PREFIX}pageSize`

export const PAGE_SIZE_OPTIONS = [10, 25, 50, 100] as const
export const DEFAULT_PAGE_SIZE = 25

function storage(): Storage | null {
  try {
    return typeof window === 'undefined' ? null : window.localStorage
  } catch {
    return null
  }
}

/** The saved rows-per-page choice, or the default if none is saved or the saved value is not an allowed one. */
export function loadPageSizePreference(): number {
  try {
    const raw = storage()?.getItem(PAGE_SIZE_KEY) ?? null
    const value = raw !== null && /^\d+$/.test(raw) ? Number(raw) : null
    return value !== null && (PAGE_SIZE_OPTIONS as readonly number[]).includes(value) ? value : DEFAULT_PAGE_SIZE
  } catch {
    return DEFAULT_PAGE_SIZE
  }
}

/** True if the choice was saved. */
export function savePageSizePreference(size: number): boolean {
  if (!(PAGE_SIZE_OPTIONS as readonly number[]).includes(size)) return false
  try {
    const store = storage()
    if (store === null) return false
    store.setItem(PAGE_SIZE_KEY, String(size))
    return true
  } catch {
    return false
  }
}

/** The keys this app has saved in the browser. */
export function storedKeys(): string[] {
  try {
    const store = storage()
    if (store === null) return []
    const keys: string[] = []
    for (let index = 0; index < store.length; index += 1) {
      const key = store.key(index)
      if (key !== null && key.startsWith(PREFIX)) keys.push(key)
    }
    return keys
  } catch {
    return []
  }
}

/** Remove everything this app saved in the browser. Returns how many items were removed. */
export function clearBrowserData(): number {
  const keys = storedKeys()
  try {
    const store = storage()
    for (const key of keys) store?.removeItem(key)
  } catch {
    return 0
  }
  return keys.length
}
