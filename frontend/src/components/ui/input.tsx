import type { ComponentProps } from 'react'
import { cn } from '@/lib/utils'

export function Input({ className, ...props }: ComponentProps<'input'>) {
  return <input className={cn('w-full rounded-lg border bg-background px-3 py-3 text-sm', className)} {...props} />
}
