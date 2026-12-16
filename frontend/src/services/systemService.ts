import type { SystemInfo } from '../types/system'
import { apiGet } from './api'

export const getSystemInfo = (signal?: AbortSignal) => apiGet<SystemInfo>('/api/system/', undefined, signal)
