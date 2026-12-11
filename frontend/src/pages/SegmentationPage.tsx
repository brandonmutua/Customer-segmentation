import { useSearchParams } from 'react-router-dom'
import KMeansSection from '../components/segmentation/KMeansSection'
import ModelToggle from '../components/segmentation/ModelToggle'
import RfmSection from '../components/segmentation/RfmSection'
import type { SegmentationState } from '../utils/segmentationQuery'
import { parseSegmentationState, toSegmentationParams } from '../utils/segmentationQuery'

export default function SegmentationPage() {
  const [searchParams, setSearchParams] = useSearchParams()
  const state = parseSegmentationState(searchParams)

  // The model, the selected segment and the page offset all live in the URL.
  const update = (next: Partial<SegmentationState>) =>
    setSearchParams(toSegmentationParams({ ...state, ...next }))

  const sectionProps = {
    segment: state.segment,
    offset: state.offset,
    onSegment: (segment: string | null) => update({ segment, offset: 0 }),
    onOffset: (offset: number) => update({ offset }),
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Segmentation</h1>
        <p className="mt-1 text-sm text-slate-600">
          Two ways of grouping Olist customers who have at least one delivered order. Customers without a delivered
          order are not in either snapshot.
        </p>
      </div>
      <ModelToggle model={state.model} onChange={(model) => update({ model, segment: null, offset: 0 })} />
      {state.model === 'rfm' ? <RfmSection {...sectionProps} /> : <KMeansSection {...sectionProps} />}
    </div>
  )
}
