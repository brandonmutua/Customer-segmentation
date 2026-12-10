import { Route, Routes } from 'react-router-dom'
import AppLayout from './layouts/AppLayout'
import { NAV_ITEMS } from './navigation'
import ComingSoon from './pages/ComingSoon'
import NotFoundPage from './pages/NotFoundPage'
import OverviewPage from './pages/OverviewPage'

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<OverviewPage />} />
        {NAV_ITEMS.filter((item) => item.path !== '/').map((item) => (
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
