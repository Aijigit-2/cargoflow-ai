import { Upload } from 'lucide-react'
import { type DragEvent, useRef, useState } from 'react'

import { FormAlert } from '@/components/ui/FormAlert'

import { useUploadDocument } from './api'

const ACCEPT = 'application/pdf,image/jpeg,image/png,image/webp'
const MAX_MB = 15

/** Drag & drop or pick several files; each is uploaded and queued for recognition. */
export function UploadZone({ shipmentId, onUploaded }: { shipmentId?: number; onUploaded?: (id: number) => void }) {
  const upload = useUploadDocument()
  const input = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)
  const [errors, setErrors] = useState<string[]>([])

  const send = async (files: FileList | null) => {
    if (!files?.length) return
    const problems: string[] = []
    for (const file of Array.from(files)) {
      if (file.size > MAX_MB * 1024 * 1024) {
        problems.push(`${file.name}: больше ${MAX_MB} МБ`)
        continue
      }
      try {
        const document = await upload.mutateAsync({ file, shipment: shipmentId })
        onUploaded?.(document.id)
      } catch (e) {
        problems.push(`${file.name}: ${e instanceof Error ? e.message : 'ошибка'}`)
      }
    }
    setErrors(problems)
    if (input.current) input.current.value = ''
  }

  const onDrop = (event: DragEvent) => {
    event.preventDefault()
    setOver(false)
    void send(event.dataTransfer.files)
  }

  return (
    <div className="space-y-2">
      <div
        onDragOver={(e) => {
          e.preventDefault()
          setOver(true)
        }}
        onDragLeave={() => setOver(false)}
        onDrop={onDrop}
        className={`flex flex-col items-center gap-2 rounded-card border-2 border-dashed p-6 text-center text-sm ${
          over ? 'border-primary bg-primary/5' : 'border-border'
        }`}
      >
        <Upload className="size-6 text-muted" aria-hidden />
        <p>
          Перетащите инвойс, упаковочный лист или CMR сюда или{' '}
          <button type="button" className="font-medium text-primary hover:text-primary-hover" onClick={() => input.current?.click()}>
            выберите файлы
          </button>
        </p>
        <p className="text-xs text-muted">PDF, JPG, PNG, WEBP до {MAX_MB} МБ. Данные будут предложены для проверки, ничего не создаётся автоматически.</p>
        {upload.isPending && <p className="text-xs text-primary">Загрузка…</p>}
        <input
          ref={input}
          type="file"
          multiple
          accept={ACCEPT}
          aria-label="Файлы документов"
          className="sr-only"
          onChange={(e) => void send(e.target.files)}
        />
      </div>
      {errors.length > 0 && <FormAlert message={errors.join('; ')} />}
    </div>
  )
}
