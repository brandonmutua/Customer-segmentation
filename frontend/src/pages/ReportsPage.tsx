import NotAvailable from '../components/NotAvailable'

export default function ReportsPage() {
  return (
    <NotAvailable
      title="Reports"
      summary="The backend has no export or reporting features."
      missing={[
        { title: 'Report export', detail: 'No endpoint returns a downloadable report or file (CSV or PDF).' },
        {
          title: 'Cohort analysis',
          detail: 'No endpoint groups customers by when they first bought and follows them over time.',
        },
        { title: 'Saved or scheduled reports', detail: 'The API is read-only and stores nothing.' },
      ]}
      available={[
        { label: 'Overview', to: '/', detail: 'Headline figures, monthly revenue and segment distributions.' },
        { label: 'Insights', to: '/insights', detail: 'Generated findings, each with how it was measured and its caveat.' },
      ]}
    />
  )
}
