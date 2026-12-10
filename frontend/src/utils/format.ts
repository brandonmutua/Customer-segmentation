const integer = new Intl.NumberFormat('en-US')
const brl = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'BRL' })
const compact = new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 })

export const formatInt = (value: number) => integer.format(value)
export const formatBrl = (value: number) => brl.format(value)
export const formatCompact = (value: number) => compact.format(value)

/** The API already returns percentages (2.24 means 2.24%), so nothing is multiplied here. */
export const formatPercent = (value: number | null, digits = 1) =>
  value === null ? 'n/a' : `${value.toFixed(digits)}%`

/** Months ("YYYY-MM") between the first and last month of an ascending list that are absent from it. */
export function missingMonths(months: string[]): string[] {
  const first = months[0]
  const last = months[months.length - 1]
  if (!first || !last) return []
  const present = new Set(months)
  const missing: string[] = []
  let year = Number(first.slice(0, 4))
  let month = Number(first.slice(5, 7))
  const lastYear = Number(last.slice(0, 4))
  const lastMonth = Number(last.slice(5, 7))
  while (year < lastYear || (year === lastYear && month <= lastMonth)) {
    const key = `${year}-${String(month).padStart(2, '0')}`
    if (!present.has(key)) missing.push(key)
    month += 1
    if (month > 12) {
      month = 1
      year += 1
    }
  }
  return missing
}
