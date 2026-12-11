interface DetectedBarcode {
  rawValue: string
}
export interface BarcodeDetectorLike {
  detect(source: HTMLVideoElement): Promise<DetectedBarcode[]>
}
type BarcodeDetectorCtor = new (options: { formats: string[] }) => BarcodeDetectorLike

export function detectorClass(): BarcodeDetectorCtor | undefined {
  return (globalThis as { BarcodeDetector?: BarcodeDetectorCtor }).BarcodeDetector
}

/** Native BarcodeDetector exists in Chrome/Edge on Android, ChromeOS and macOS; elsewhere the camera button is hidden. */
export function isCameraScanSupported(): boolean {
  return Boolean(detectorClass() && navigator.mediaDevices?.getUserMedia)
}
