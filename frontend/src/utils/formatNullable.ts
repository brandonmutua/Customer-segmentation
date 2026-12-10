import { formatBrl, formatInt } from './format'

// Any field from the API can be null. Show "n/a", never zero.
export const intOrNa = (value: number | null) => (value === null ? 'n/a' : formatInt(value))
export const brlOrNa = (value: number | null) => (value === null ? 'n/a' : formatBrl(value))
export const decimalOrNa = (value: number | null, digits = 2) =>
  value === null ? 'n/a' : value.toFixed(digits)
export const textOrNa = (value: string | null) => value ?? 'n/a'

/** The API sends "YYYY-MM-DDTHH:MM:SS" with no time zone; show it as stored. */
export const timestampOrNa = (value: string | null) => (value === null ? 'n/a' : value.replace('T', ' '))

export const yesNoOrNa = (value: boolean | null) => {
  if (value === null) return 'n/a'
  return value ? 'Yes' : 'No'
}
