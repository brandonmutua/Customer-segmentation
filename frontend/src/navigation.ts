export interface NavItem {
  path: string
  label: string
}

// Pages that show real data from the API.
export const NAV_ITEMS: NavItem[] = [
  { path: '/', label: 'Overview' },
  { path: '/customers', label: 'Customers' },
  { path: '/segmentation', label: 'Segmentation' },
  { path: '/predictions', label: 'Repeat purchase' },
  { path: '/clv', label: 'Customer lifetime value' },
  { path: '/retention', label: 'Retention' },
  { path: '/insights', label: 'Insights' },
  { path: '/reports', label: 'Reports' },
  { path: '/data', label: 'Data management' },
]

// Pages that are not built yet, or that the backend does not support. They show no data.
export const UNAVAILABLE_ITEMS: NavItem[] = [
  { path: '/prediction-studio', label: 'Prediction Studio' },
  { path: '/settings', label: 'Settings' },
]
