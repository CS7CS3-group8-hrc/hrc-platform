function Loading({ text = 'Loading...' }: { text?: string }) {
  return (
    <p role="status" className="text-heading/50">
      {text}
    </p>
  )
}

export default Loading
