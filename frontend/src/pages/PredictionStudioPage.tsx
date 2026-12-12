import NotAvailable from '../components/NotAvailable'

export default function PredictionStudioPage() {
  return (
    <NotAvailable
      title="Prediction Studio"
      summary="The backend can return scores it has already stored for existing customers. It cannot score new data, so uploading a dataset or typing in values is not possible yet."
      missing={[
        { title: 'CSV upload', detail: 'No endpoint accepts a dataset for scoring.' },
        { title: 'Manual prediction', detail: 'No endpoint scores a single set of typed-in values.' },
        {
          title: 'Model input schemas',
          detail:
            'No endpoint lists the input features each model expects, so a column-mapping or entry form cannot be built from the API.',
        },
        { title: 'Background prediction jobs', detail: 'No endpoint starts or tracks a scoring job for large files.' },
        {
          title: 'Prediction history',
          detail: 'The API stores nothing per request, so there is no history of past predictions to show.',
        },
      ]}
      available={[
        {
          label: 'Stored repeat-purchase scores',
          to: '/predictions',
          detail: 'Look up the scores of both models for existing customers, by snapshot date.',
        },
      ]}
      note="Both models need engineered per-customer features (14 for Logistic Regression, 17 for LightGBM), such as the average gap between orders and the freight ratio. A raw order file could not be scored without repeating the warehouse's feature engineering, so this is a backend design question before it is a screen."
    />
  )
}
