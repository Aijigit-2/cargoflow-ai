import { useEffect, useRef, useState } from 'react'

import { Button } from '@/components/ui/Button'
import { FormAlert } from '@/components/ui/FormAlert'

import { detectorClass } from './barcode'

export function CameraScanner({ onDetected, onClose }: { onDetected: (code: string) => void; onClose: () => void }) {
  const videoRef = useRef<HTMLVideoElement>(null)
  const onDetectedRef = useRef(onDetected)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    onDetectedRef.current = onDetected
  }, [onDetected])

  useEffect(() => {
    const Detector = detectorClass()
    if (!Detector) return
    let stream: MediaStream | undefined
    let timer: number | undefined
    let stopped = false
    const detector = new Detector({ formats: ['qr_code', 'code_128'] })

    const scan = async () => {
      const video = videoRef.current
      if (stopped || !video) return
      try {
        const codes = video.readyState >= 2 ? await detector.detect(video) : []
        if (codes[0]?.rawValue) {
          onDetectedRef.current(codes[0].rawValue)
          return
        }
      } catch {
        /* a frame that could not be analysed — try the next one */
      }
      timer = window.setTimeout(() => void scan(), 250)
    }

    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: 'environment' } })
      .then((media) => {
        stream = media
        if (stopped || !videoRef.current) return
        videoRef.current.srcObject = media
        void videoRef.current.play()
        void scan()
      })
      .catch(() => setError('Нет доступа к камере. Разрешите доступ в браузере или введите код вручную.'))

    return () => {
      stopped = true
      window.clearTimeout(timer)
      stream?.getTracks().forEach((track) => track.stop())
    }
  }, [])

  return (
    <div className="space-y-2 rounded-md border border-border p-3">
      <FormAlert message={error} />
      <video ref={videoRef} muted playsInline className="aspect-video w-full rounded bg-text/90 object-cover" />
      <div className="flex justify-between text-sm text-muted">
        <span>Наведите камеру на QR-код или штрихкод этикетки.</span>
        <Button variant="ghost" onClick={onClose}>
          Закрыть
        </Button>
      </div>
    </div>
  )
}
