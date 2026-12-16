import { useQuery } from '@tanstack/react-query'
import { getSystemInfo } from '../services/systemService'

export const useSystemInfo = () =>
  useQuery({ queryKey: ['system', 'info'], queryFn: ({ signal }) => getSystemInfo(signal) })
