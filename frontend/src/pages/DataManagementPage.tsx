import NotAvailable from '../components/NotAvailable'

export default function DataManagementPage() {
  return (
    <NotAvailable
      title="Data management"
      summary="The backend does not manage datasets. It reads a fixed warehouse snapshot and fixed model files."
      missing={[
        { title: 'Uploads and imports', detail: 'No endpoint accepts datasets, and the API is read-only, so there is no upload history.' },
        { title: 'Data quality status', detail: 'No endpoint reports data quality checks.' },
        {
          title: 'Last-update timestamp',
          detail:
            'No response says when the underlying data was refreshed. Snapshot dates are shown where they exist, but they describe the data, not when it was loaded.',
        },
        { title: 'List of datasets', detail: 'No endpoint lists the available datasets.' },
      ]}
      available={[
        {
          label: 'Overview',
          to: '/',
          detail: 'The Olist dataset name, its order period and record counts.',
        },
        {
          label: 'Customer lifetime value',
          to: '/clv',
          detail: 'The Online Retail II dataset name, its period and the number of customers scored.',
        },
        {
          label: 'Repeat purchase',
          to: '/predictions',
          detail: 'The snapshot dates the scores are computed for.',
        },
      ]}
    />
  )
}
