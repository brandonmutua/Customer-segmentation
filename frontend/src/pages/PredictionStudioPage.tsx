import { Link } from 'react-router-dom'
import Card from '../components/Card'

// This page makes no API calls. The backend can now score typed-in values; the screen for it is not built yet.
export default function PredictionStudioPage() {
  return (
    <div className="space-y-6">
      <div>
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-semibold">Prediction Studio</h1>
          <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-900">
            Screen not built yet
          </span>
        </div>
        <p className="mt-2 max-w-3xl text-sm text-slate-600">
          The backend can now score values you supply with both repeat-purchase models. This page, the form and the file
          mapping that go with it, is the next stage of the app.
        </p>
      </div>

      <Card title="What the backend can do now">
        <ul className="list-disc space-y-2 pl-5 text-sm text-slate-700">
          <li>Describe the features each model needs (14 for Logistic Regression, 17 for LightGBM), which are required, and the range seen in the stored data.</li>
          <li>Score rows of those features with either model or both, returning a ranking score and a percentile for each row.</li>
          <li>Reject invalid rows with the reason for each, without scoring anything.</li>
          <li>Keep nothing: values you send are not stored.</li>
        </ul>
      </Card>

      <Card title="What it cannot do">
        <ul className="list-disc space-y-2 pl-5 text-sm text-slate-700">
          <li>Work from raw orders. The features are engineered per customer, such as the average gap between orders, so they have to be calculated first.</li>
          <li>Return probabilities. Scores rank customers, and percentiles compare a score with the stored scores of one snapshot that the models were trained on.</li>
          <li>Keep a history of predictions. Nothing is stored on the server.</li>
        </ul>
      </Card>

      <Card title="What you can do today">
        <Link to="/predictions" className="text-sm font-medium text-brand underline-offset-2 hover:underline">
          Stored repeat-purchase scores
        </Link>
        <p className="text-xs text-slate-600">Look up the scores of both models for existing customers, by snapshot date.</p>
      </Card>
    </div>
  )
}
