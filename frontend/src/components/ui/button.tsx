import type { ComponentProps } from 'react'
import { cva, type VariantProps } from 'class-variance-authority'
import { cn } from '@/lib/utils'

const variants = cva('inline-flex items-center justify-center gap-2 rounded-lg text-sm font-semibold disabled:opacity-60', {
  variants: { variant: {
    default: 'bg-primary text-primary-foreground px-4 py-3 hover:brightness-95',
    icon: 'size-10 hover:bg-secondary',
  } },
  defaultVariants: { variant: 'default' },
})

export function Button({ className, variant, ...props }: ComponentProps<'button'> & VariantProps<typeof variants>) {
  return <button type="button" className={cn(variants({ variant }), className)} {...props} />
}
