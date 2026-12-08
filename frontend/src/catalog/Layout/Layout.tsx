import type { ReactNode } from 'react'

export const Column = ({ children }: { children: ReactNode }) => (
  <div className="part-col">{children}</div>
)

export const Row = ({ children }: { children: ReactNode }) => (
  <div className="part-row">{children}</div>
)
