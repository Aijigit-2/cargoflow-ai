import { Check, Copy } from 'lucide-react'
import { useState } from 'react'

import { Button } from '@/components/ui/Button'

/** Read-only value with a copy button (falls back to selecting the text if the clipboard is blocked). */
export function CopyField({ value, label }: { value: string; label: string }) {
  const [copied, setCopied] = useState(false)
  const [input, setInput] = useState<HTMLInputElement | null>(null)

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(value)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      input?.select()
    }
  }

  return (
    <div className="flex gap-2">
      <input
        ref={setInput}
        readOnly
        aria-label={label}
        value={value}
        onFocus={(e) => e.target.select()}
        className="min-w-0 flex-1 rounded-md border border-border bg-background px-3 py-2 font-mono text-xs"
      />
      <Button variant="secondary" onClick={() => void copy()} aria-label={`Копировать: ${label}`}>
        {copied ? <Check className="size-4 text-success" aria-hidden /> : <Copy className="size-4" aria-hidden />}
        {copied ? 'Скопировано' : 'Копировать'}
      </Button>
    </div>
  )
}
