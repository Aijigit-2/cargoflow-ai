import { Camera, ScanLine } from 'lucide-react'
import { type FormEvent, useState } from 'react'

import { Button } from '@/components/ui/Button'

import { isCameraScanSupported } from './barcode'
import { CameraScanner } from './CameraScanner'

/** Code input for a USB/Bluetooth scanner (they type + Enter) with an optional camera scanner. */
export function ScanInput({ onCode, loading }: { onCode: (code: string) => void; loading?: boolean }) {
  const [value, setValue] = useState('')
  const [cameraOpen, setCameraOpen] = useState(false)

  const submit = (event: FormEvent) => {
    event.preventDefault()
    const code = value.trim()
    if (code) onCode(code)
  }

  return (
    <div className="space-y-3">
      <form onSubmit={submit} className="flex flex-wrap gap-2">
        <label className="sr-only" htmlFor="scan-code">
          Код груза
        </label>
        <div className="relative min-w-64 flex-1">
          <ScanLine className="absolute top-2.5 left-3 size-4 text-muted" aria-hidden />
          <input
            id="scan-code"
            autoFocus
            value={value}
            onChange={(e) => setValue(e.target.value)}
            placeholder="Отсканируйте этикетку или введите трек-номер / № груза"
            className="block w-full rounded-md border border-border bg-surface py-2 pr-3 pl-9 font-mono text-sm focus:border-primary focus:ring-2 focus:ring-primary/30 focus:outline-none"
          />
        </div>
        <Button type="submit" loading={loading}>
          Найти
        </Button>
        {isCameraScanSupported() && (
          <Button variant="secondary" onClick={() => setCameraOpen(true)}>
            <Camera className="size-4" aria-hidden /> Камера
          </Button>
        )}
      </form>
      {cameraOpen && (
        <CameraScanner
          onClose={() => setCameraOpen(false)}
          onDetected={(code) => {
            setCameraOpen(false)
            setValue(code)
            onCode(code)
          }}
        />
      )}
    </div>
  )
}
