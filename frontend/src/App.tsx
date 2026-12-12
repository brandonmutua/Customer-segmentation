import { Route, Routes } from 'react-router-dom'
import AppLayout from './layouts/AppLayout'
import ClvPage from './pages/ClvPage'
import CustomerDetailPage from './pages/CustomerDetailPage'
import CustomerListPage from './pages/CustomerListPage'
import DataManagementPage from './pages/DataManagementPage'
import InsightsPage from './pages/InsightsPage'
import NotFoundPage from './pages/NotFoundPage'
import OverviewPage from './pages/OverviewPage'
import PredictionStudioPage from './pages/PredictionStudioPage'
import PredictionsPage from './pages/PredictionsPage'
import ReportsPage from './pages/ReportsPage'
import RetentionPage from './pages/RetentionPage'
import SegmentationPage from './pages/SegmentationPage'
import SettingsPage from './pages/SettingsPage'

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        {/* Pages with real data */}
        <Route index element={<OverviewPage />} />
        <Route path="customers" element={<CustomerListPage />} />
        <Route path="customers/:customerId" element={<CustomerDetailPage />} />
        <Route path="segmentation" element={<SegmentationPage />} />
        <Route path="predictions" element={<PredictionsPage />} />
        <Route path="clv" element={<ClvPage />} />
        <Route path="insights" element={<InsightsPage />} />
        {/* Features the backend does not support */}
        <Route path="prediction-studio" element={<PredictionStudioPage />} />
        <Route path="retention" element={<RetentionPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="data" element={<DataManagementPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  )
}
