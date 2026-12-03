import type { ReactNode } from 'react'

const tones = {
  red: 'bg-red-100 text-red-700',
  amber: 'bg-amber-100 text-amber-700',
  blue: 'bg-blue-100 text-blue-700',
  green: 'bg-green-100 text-green-700',
  teal: 'bg-primary-soft text-primary',
  grey: 'bg-page text-heading/60',
}

export type BadgeTone = keyof typeof tones

// A small coloured label. Always put words inside, so meaning isn't shown by colour alone.
function Badge({ tone, children }: { tone: BadgeTone; children: ReactNode }) {
  return (
    <span
      className={`inline-block whitespace-nowrap rounded-full px-3 py-1 text-xs font-medium ${tones[tone]}`}
    >
      {children}
    </span>
  )
}

export default Badge
