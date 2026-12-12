import NotAvailable from '../components/NotAvailable'

export default function RetentionPage() {
  return (
    <NotAvailable
      title="Retention"
      summary="The backend does not produce retention recommendations or a prioritised customer list, so none are shown here."
      missing={[
        {
          title: 'Retention actions',
          detail: 'The API returns no recommended actions, and this app does not make any up.',
        },
        {
          title: 'Customer prioritisation',
          detail:
            'No endpoint combines segments, repeat-purchase scores and customer value into a ranked list of customers who need attention.',
        },
        {
          title: 'Scores by segment',
          detail: 'No endpoint reports repeat-purchase scores aggregated by RFM segment or K-Means cluster.',
        },
      ]}
      available={[
        {
          label: 'At-risk customers (RFM)',
          to: '/segmentation?segment=At-risk%20customers',
          detail: 'Customers with repeat purchases whose last order was long ago.',
        },
        {
          label: 'Lapsed high-value customers (RFM)',
          to: '/segmentation?segment=Lapsed%20high-value',
          detail: 'High spenders who have not bought recently.',
        },
        {
          label: 'Repeat-purchase scores',
          to: '/predictions',
          detail: 'Scores from both models, with their recorded performance and caveats.',
        },
        {
          label: 'Customer pages',
          to: '/customers',
          detail: 'Each customer page shows their segments and scores together.',
        },
      ]}
      note="Segment names describe past behaviour. They do not predict what a customer will do next."
    />
  )
}
