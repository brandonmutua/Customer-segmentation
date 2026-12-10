import { Link, useParams } from 'react-router-dom'
import ErrorState from '../components/ErrorState'
import PredictionCard from '../components/customer/PredictionCard'
import ProfileCard from '../components/customer/ProfileCard'
import RecentOrdersCard from '../components/customer/RecentOrdersCard'
import SegmentCards from '../components/customer/SegmentCards'
import { useCustomerDetail } from '../hooks/useCustomers'
import { ApiError, describeError } from '../services/api'
import { isValidCustomerId } from '../utils/customerQuery'

const BackLink = () => (
  <Link to="/customers" className="text-sm text-brand underline-offset-2 hover:underline">
    ← All customers
  </Link>
)

export default function CustomerDetailPage() {
  const { customerId = '' } = useParams<{ customerId: string }>()
  const valid = isValidCustomerId(customerId)
  const query = useCustomerDetail(customerId, valid)
  const retry = () => void query.refetch()

  if (!valid) {
    return (
      <div className="space-y-3">
        <BackLink />
        <h1 className="text-2xl font-semibold">Customer not found</h1>
        <p className="text-sm text-slate-600">
          A customer ID is exactly 32 characters, using only the digits 0-9 and the letters a-f.
        </p>
      </div>
    )
  }

  if (query.isPending) {
    return (
      <div className="space-y-3">
        <BackLink />
        <div aria-busy="true" className="h-40 animate-pulse rounded-xl bg-slate-100" />
      </div>
    )
  }

  if (query.isError) {
    const notFound = query.error instanceof ApiError && query.error.status === 404
    return (
      <div className="space-y-3">
        <BackLink />
        {notFound ? (
          <>
            <h1 className="text-2xl font-semibold">Customer not found</h1>
            <p className="text-sm text-slate-600">
              No customer with this ID is available. Customers who have orders but no row in the customer table are
              also reported as not found.
            </p>
          </>
        ) : (
          <ErrorState message={describeError(query.error)} onRetry={retry} />
        )}
      </div>
    )
  }

  const detail = query.data
  return (
    <div className="space-y-6">
      <BackLink />
      <div>
        <h1 className="text-2xl font-semibold">Customer</h1>
        <p className="mt-1 break-all font-mono text-xs text-slate-600">{detail.customer_unique_id}</p>
      </div>
      <ProfileCard profile={detail.profile} />
      <SegmentCards detail={detail} onRetry={retry} />
      <PredictionCard detail={detail} onRetry={retry} />
      <RecentOrdersCard orders={detail.recent_orders} />
    </div>
  )
}
