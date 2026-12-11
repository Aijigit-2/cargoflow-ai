import { screen, waitFor, within } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import { api } from '@/services/api'
import { customer, page } from '@/test/fixtures'
import { makeUser, renderRoute } from '@/test/renderWithProviders'
import type { CargoDocument } from '@/types/documents'

afterEach(() => vi.restoreAllMocks())

const doc: CargoDocument = {
  id: 9,
  original_name: 'invoice-118.pdf',
  content_type: 'application/pdf',
  size: 5000,
  page_count: 1,
  doc_type: 'INVOICE',
  doc_type_label: 'Инвойс / счёт',
  doc_type_confidence: 0.69,
  status: 'NEEDS_REVIEW',
  visible_to_client: false,
  status_label: 'Ждёт проверки',
  error: '',
  shipment: null,
  uploaded_by_name: 'Айбек',
  created_at: '2026-12-10T09:00:00Z',
  processed_at: '2026-12-10T09:00:05Z',
  pages: [{ number: 1, width: 595, height: 842, source: 'pdf-text', preview_url: 'http://s3/page-1.png?sig' }],
  extracted_fields: [
    { name: 'gross_weight_kg', value: '1250.5', confidence: 0.9, page: 1, bbox: [0.1, 0.3, 0.6, 0.33], evidence: 'Gross weight: 1 250,5 kg' },
    { name: 'pieces', value: '12', confidence: 0.9, page: 1, bbox: [0.1, 0.25, 0.5, 0.28], evidence: 'Total packages: 12 CTNS' },
    { name: 'sender_name', value: 'Yiwu Shoes Trading Co., Ltd', confidence: 0.9, page: 1, bbox: [0.1, 0.1, 0.7, 0.13], evidence: '' },
    { name: 'recipient_name', value: 'Эрлан Асанов', confidence: 0.55, page: 1, bbox: null, evidence: '' },
    { name: 'recipient_phone', value: '+996555123456', confidence: 0.54, page: 1, bbox: null, evidence: '' },
    { name: 'total_amount', value: '8400.00', confidence: 0.9, page: 1, bbox: null, evidence: '' },
  ],
  ocr: { engine: 'pdf-text', engine_version: 'pymupdf', mean_confidence: 1, duration_ms: 120, text: '' },
  duplicate_of: null,
  confirmed_data: {},
  review_comment: '',
  reviewed_by_name: null,
  reviewed_at: null,
}

function mockGet(document = doc) {
  return vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/documents/9/') return { data: document }
    if (url === '/documents/') return page([document])
    if (url === '/customers/') return page([customer])
    if (url === `/customers/${customer.id}/`) return { data: customer }
    throw new Error(`unexpected GET ${url}`)
  })
}

test('review form is prefilled from the document and sends only what the person confirmed', async () => {
  mockGet()
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { ...doc, status: 'CONFIRMED', shipment: { id: 77, internal_number: 'S-000077', tracking_number: 'CF' } } })
  const { router } = renderRoute('/documents/9', makeUser('MANAGER'))

  const weight = await screen.findByLabelText('Вес, кг')
  expect(weight).toHaveValue('1250.5')
  expect(screen.getByLabelText('Мест')).toHaveValue('12')
  expect(screen.getByLabelText('Отправитель')).toHaveValue('Yiwu Shoes Trading Co., Ltd')
  // hovering a found field outlines its line on the page preview
  await userEvent.hover(screen.getByRole('button', { name: /Вес брутто/ }))
  expect(screen.getByTestId('field-highlight')).toBeInTheDocument()

  await userEvent.click(screen.getByRole('button', { name: 'Подтвердить и создать груз' }))
  expect(await screen.findByText('Выберите клиента')).toBeInTheDocument()
  expect(post).not.toHaveBeenCalled()

  await userEvent.selectOptions(screen.getByLabelText('Клиент'), String(customer.id))
  await userEvent.type(screen.getByLabelText('Описание груза'), 'Обувь')
  await userEvent.clear(screen.getByLabelText('Мест'))
  await userEvent.type(screen.getByLabelText('Мест'), '11')
  await userEvent.type(screen.getByLabelText('Город отправления'), 'Yiwu')
  await userEvent.type(screen.getByLabelText('Город назначения'), 'Бишкек')
  await userEvent.click(screen.getByRole('button', { name: 'Подтвердить и создать груз' }))

  await waitFor(() => expect(post).toHaveBeenCalled())
  const [url, body] = post.mock.calls[0] as [string, { action: string; doc_type: string; shipment: Record<string, unknown> }]
  expect(url).toBe('/documents/9/confirm/')
  expect(body.action).toBe('create')
  expect(body.doc_type).toBe('INVOICE')
  expect(body.shipment).toMatchObject({ customer: customer.id, pieces: 11, weight_kg: '1250.5', recipient_phone: '+996555123456' })
  expect(body.shipment.price).toBeNull() // the invoice total is NOT the transport price
  await waitFor(() => expect(router.state.location.pathname).toBe('/shipments/77'))
})

test('dispatcher sees the document but cannot confirm it', async () => {
  mockGet()
  renderRoute('/documents/9', makeUser('DISPATCHER'))
  expect(await screen.findByText('Проверку подтверждает владелец или менеджер.')).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Подтвердить и создать груз' })).not.toBeInTheDocument()
})

test('failed document shows the reason and can be re-run', async () => {
  mockGet({ ...doc, status: 'FAILED', status_label: 'Ошибка', error: 'Не удалось загрузить модели PaddleOCR', extracted_fields: [], pages: [] })
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { ...doc, status: 'QUEUED' } })
  renderRoute('/documents/9', makeUser('OWNER'))
  expect(await screen.findAllByText('Не удалось загрузить модели PaddleOCR')).not.toHaveLength(0)
  await userEvent.click(screen.getByRole('button', { name: /Распознать заново/ }))
  await waitFor(() => expect(post).toHaveBeenCalledWith('/documents/9/reprocess/'))
})

test('uploading from the list sends multipart form data', async () => {
  mockGet()
  const post = vi.spyOn(api, 'post').mockResolvedValue({ data: { ...doc, id: 10, status: 'QUEUED' } })
  renderRoute('/documents', makeUser('MANAGER'))
  const table = await screen.findByRole('table')
  expect(within(table).getByRole('link', { name: 'invoice-118.pdf' })).toBeInTheDocument()

  const file = new File(['%PDF-1.7'], 'cmr.pdf', { type: 'application/pdf' })
  await userEvent.upload(screen.getByLabelText('Файлы документов'), file)
  await waitFor(() => expect(post).toHaveBeenCalled())
  const [url, form] = post.mock.calls[0] as [string, FormData]
  expect(url).toBe('/documents/')
  expect((form.get('file') as File).name).toBe('cmr.pdf')
})

test('warehouse role has no access to documents', async () => {
  mockGet()
  renderRoute('/documents', makeUser('WAREHOUSE'))
  expect(await screen.findByText(/нет доступа|Недостаточно прав/i)).toBeInTheDocument()
})
