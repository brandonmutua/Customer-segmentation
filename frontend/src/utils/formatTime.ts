/** An ISO timestamp shown in UTC, so the time means the same to everyone. An unreadable value is shown as it is. */
export function formatUtc(value: string | null): string {
  if (value === null) return 'n/a'
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) return value
  return `${parsed.toISOString().slice(0, 19).replace('T', ' ')} UTC`
}
