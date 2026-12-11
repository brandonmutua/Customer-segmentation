import { formatCompact } from './format'

// CLV amounts are formatted as pounds because the API's currency text says GBP.
// scripts/check-clv-contract.mjs fails if that text ever stops starting with "GBP".
const gbp = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'GBP' })
const gbpWhole = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'GBP', maximumFractionDigits: 0 })

export const formatGbp = (value: number) => gbp.format(value)
export const formatGbpWhole = (value: number) => gbpWhole.format(value)
export const formatGbpCompact = (value: number) => `£${formatCompact(value)}`
export const formatFraction = (value: number, digits = 3) => value.toFixed(digits)
