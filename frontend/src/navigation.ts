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
  { path: '/insights', label: 'Insights' },
]

// Pages for features the backend does not support. They explain what is missing and show no data.
export const UNAVAILABLE_ITEMS: NavItem[] = [
  { path: '/prediction-studio', label: 'Prediction Studio' },
  { path: '/retention', label: 'Retention' },
  { path: '/reports', label: 'Reports' },
  { path: '/data', label: 'Data management' },
  { path: '/settings', label: 'Settings' },
]
