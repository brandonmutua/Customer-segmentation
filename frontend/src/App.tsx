import { Route, Routes } from 'react-router-dom'
import AppLayout from './layouts/AppLayout'
import { NAV_ITEMS } from './navigation'
import ClvPage from './pages/ClvPage'
import ComingSoon from './pages/ComingSoon'
import CustomerDetailPage from './pages/CustomerDetailPage'
import CustomerListPage from './pages/CustomerListPage'
import NotFoundPage from './pages/NotFoundPage'
import OverviewPage from './pages/OverviewPage'
import PredictionsPage from './pages/PredictionsPage'
import SegmentationPage from './pages/SegmentationPage'

// Pages that have real data. Everything else in the navigation shows a placeholder until its stage.
const IMPLEMENTED = new Set(['/', '/customers', '/segmentation', '/predictions', '/clv'])

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<OverviewPage />} />
        <Route path="customers" element={<CustomerListPage />} />
        <Route path="customers/:customerId" element={<CustomerDetailPage />} />
        <Route path="segmentation" element={<SegmentationPage />} />
        <Route path="predictions" element={<PredictionsPage />} />
        <Route path="clv" element={<ClvPage />} />
        {NAV_ITEMS.filter((item) => !IMPLEMENTED.has(item.path)).map((item) => (
          <Route
            key={item.path}
            path={item.path}
            element={<ComingSoon title={item.label} stage={item.stage} />}
          />
        ))}
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
