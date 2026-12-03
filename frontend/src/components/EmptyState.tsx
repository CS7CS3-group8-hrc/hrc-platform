function EmptyState({ text }: { text: string }) {
  return (
    <p className="rounded-xl border border-dashed border-border bg-surface px-4 py-8 text-center text-sm text-heading/50">
      {text}
    </p>
  )
}

export default EmptyState
