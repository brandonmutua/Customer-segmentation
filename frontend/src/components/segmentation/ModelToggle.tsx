import type { SegmentationModel } from '../../utils/segmentationQuery'

const OPTIONS: { value: SegmentationModel; label: string }[] = [
  { value: 'rfm', label: 'RFM segments' },
  { value: 'kmeans', label: 'K-Means clusters' },
]

interface ModelToggleProps {
  model: SegmentationModel
  onChange: (model: SegmentationModel) => void
}

export default function ModelToggle({ model, onChange }: ModelToggleProps) {
  return (
    <div role="group" aria-label="Segmentation model" className="inline-flex rounded-lg border border-slate-300 bg-white p-1">
      {OPTIONS.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={model === option.value}
          onClick={() => onChange(option.value)}
          className={`rounded-md px-4 py-1.5 text-sm font-medium ${
            model === option.value ? 'bg-brand text-white' : 'text-slate-700 hover:bg-slate-100'
          }`}
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}
