export interface NavItem {
  path: string
  label: string
  /** Build stage in which the page gets real data. */
  stage: string
}

// Only pages the API can support. Pages for features the backend does not have are not listed.
export const NAV_ITEMS: NavItem[] = [
  { path: '/', label: 'Overview', stage: 'F2' },
  { path: '/customers', label: 'Customers', stage: 'F3' },
  { path: '/segmentation', label: 'Segmentation', stage: 'F4' },
  { path: '/predictions', label: 'Repeat purchase', stage: 'F5' },
  { path: '/clv', label: 'Customer lifetime value', stage: 'F6' },
  { path: '/insights', label: 'Insights', stage: 'F7' },
]
