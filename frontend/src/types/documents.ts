export type DocumentType = 'INVOICE' | 'PACKING_LIST' | 'CMR' | 'CUSTOMS_DECLARATION' | 'OTHER'
export type DocumentStatus = 'QUEUED' | 'PROCESSING' | 'NEEDS_REVIEW' | 'CONFIRMED' | 'REJECTED' | 'FAILED'

export const documentTypeLabels: Record<DocumentType, string> = {
  INVOICE: 'Инвойс / счёт',
  PACKING_LIST: 'Упаковочный лист',
  CMR: 'CMR / накладная',
  CUSTOMS_DECLARATION: 'Таможенная декларация',
  OTHER: 'Другое',
}

export const documentStatusLabels: Record<DocumentStatus, string> = {
  QUEUED: 'В очереди',
  PROCESSING: 'Распознаётся',
  NEEDS_REVIEW: 'Ждёт проверки',
  CONFIRMED: 'Подтверждён',
  REJECTED: 'Отклонён',
  FAILED: 'Ошибка',
}

export const fieldLabels: Record<string, string> = {
  document_number: 'Номер документа',
  document_date: 'Дата документа',
  sender_name: 'Отправитель',
  recipient_name: 'Получатель',
  recipient_phone: 'Телефон',
  gross_weight_kg: 'Вес брутто, кг',
  pieces: 'Мест',
  total_amount: 'Сумма по документу',
  currency: 'Валюта',
}

export interface DocumentListItem {
  id: number
  original_name: string
  content_type: string
  size: number
  page_count: number | null
  doc_type: DocumentType
  doc_type_label: string
  doc_type_confidence: number | null
  status: DocumentStatus
  visible_to_client: boolean
  status_label: string
  error: string
  shipment: { id: number; internal_number: string; tracking_number: string } | null
  uploaded_by_name: string | null
  created_at: string
  processed_at: string | null
}

export interface DocumentPage {
  number: number
  width: number
  height: number
  source: string
  preview_url: string
}

export interface ExtractedField {
  name: string
  value: string
  confidence: number
  page: number | null
  bbox: [number, number, number, number] | null
  evidence: string
}

export interface CargoDocument extends DocumentListItem {
  pages: DocumentPage[]
  extracted_fields: ExtractedField[]
  ocr: { engine: string; engine_version: string; mean_confidence: number | null; duration_ms: number; text: string } | null
  duplicate_of: number | null
  confirmed_data: Record<string, string>
  review_comment: string
  reviewed_by_name: string | null
  reviewed_at: string | null
}
