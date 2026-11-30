import type { ReactNode } from 'react'

function SectionHeading({ children }: { children: ReactNode }) {
  return (
    <h2 className="mb-4 text-sm font-medium uppercase tracking-wide text-heading/50">{children}</h2>
  )
}

export default SectionHeading
