interface ComingSoonProps {
  title: string
  stage: string
}

export default function ComingSoon({ title, stage }: ComingSoonProps) {
  return (
    <div className="space-y-2">
      <h1 className="text-2xl font-semibold">{title}</h1>
      <p className="text-sm text-slate-600">This page is built in stage {stage}.</p>
    </div>
  )
}
