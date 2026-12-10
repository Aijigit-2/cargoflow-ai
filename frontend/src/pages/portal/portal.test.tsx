import { screen, waitFor, within } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import { ApiError, api } from '@/services/api'
import { customer, page, shipment } from '@/test/fixtures'
import { makeUser, renderRoute } from '@/test/renderWithProviders'
import type { PortalShipment, PublicTracking } from '@/types/portal'

afterEach(() => vi.restoreAllMocks())

const clientUser = makeUser('CLIENT', {
  email: 'buyer@example.kg',
  memberships: [{ organization_id: 1, organization_name: 'Silk Road Cargo', organization_slug: 'silk-road', role: 'CLIENT' }],
})

const portalShipment: PortalShipment = {
  tracking_number: 'CF7K2M9QX4TB',
  description: 'Одежда, 3 мешка',
  status: 'IN_TRANSIT',
  status_label: 'В пути',
  status_changed_at: '2026-12-11T06:00:00Z',
  origin_country: 'CN',
  origin_city: 'Guangzhou',
  destination_country: 'KG',
  destination_city: 'Бишкек',
  pieces: 3,
  weight_kg: '42.500',
  planned_delivery_date: '2026-12-20',
  created_at: '2026-12-10T09:00:00Z',
  cargo_type: 'TEXTILE',
  sender_name: 'Guangzhou Textile Co',
  recipient_name: 'Асель',
  recipient_phone: '+996 700 111 222',
  recipient_address: '',
  volume_m3: '0.120',
  price: '1500.00',
  currency: 'KGS',
  timeline: [
    { status: 'CREATED', status_label: 'Создан', at: '2026-12-10T09:00:00Z' },
    { status: 'IN_TRANSIT', status_label: 'В пути', at: '2026-12-11T06:00:00Z' },
  ],
  documents: [
    { id: 5, original_name: 'invoice-118.pdf', doc_type: 'INVOICE', doc_type_label: 'Инвойс / счёт', content_type: 'application/pdf', size: 5000, created_at: '2026-12-10T09:00:00Z' },
  ],
}

const me = { organization_name: 'Silk Road Cargo', organization_slug: 'silk-road', customer_name: 'Ош Текстиль', public_tracking_enabled: true }

function mockPortal(link: string | null = null) {
  return vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/portal/me/') return { data: me }
    if (url === '/portal/shipments/') return page([portalShipment])
    if (url === '/portal/shipments/CF7K2M9QX4TB/') return { data: portalShipment }
    if (url === '/portal/shipments/CF7K2M9QX4TB/tracking-link/') return { data: { enabled: true, url: link, created_at: null } }
    throw new Error(`unexpected GET ${url}`)
  })
}

test('a client is sent from the staff panel to the portal and sees own shipments', async () => {
  const get = mockPortal()
  const { router } = renderRoute('/shipments', clientUser)

  await waitFor(() => expect(router.state.location.pathname).toBe('/portal'))
  expect(await screen.findByText('CF7K2M9QX4TB')).toBeInTheDocument()
  expect(await screen.findByText('Ош Текстиль')).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'Грузы' })).not.toBeInTheDocument()
  // Portal calls name the client company explicitly.
  const call = get.mock.calls.find(([url]) => url === '/portal/shipments/')
  expect(call?.[1]?.headers).toEqual({ 'X-Organization': 'silk-road' })
})

test('portal shipment page shows timeline, shared documents and creates a share link', async () => {
  mockPortal()
  const post = vi.spyOn(api, 'post').mockResolvedValue({
    data: { enabled: true, url: 'http://localhost:5173/t/secret-token', created_at: '2026-12-10T10:00:00Z' },
  })
  renderRoute('/portal/shipments/CF7K2M9QX4TB', clientUser)

  const history = await screen.findByRole('list', { name: 'История статусов' })
  expect(within(history).getAllByRole('listitem')).toHaveLength(2)
  expect(screen.getByText('invoice-118.pdf')).toBeInTheDocument()
  expect(screen.getByText('1 500,00 KGS')).toBeInTheDocument()

  await userEvent.click(await screen.findByRole('button', { name: 'Получить ссылку' }))
  expect(await screen.findByDisplayValue('http://localhost:5173/t/secret-token')).toBeInTheDocument()
  expect(post).toHaveBeenCalledWith('/portal/shipments/CF7K2M9QX4TB/tracking-link/', null, {
    headers: { 'X-Organization': 'silk-road' },
  })
})

test('staff user opening the portal is sent to the panel', async () => {
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/shipments/') return page([shipment])
    throw new Error(url)
  })
  const { router } = renderRoute('/portal', makeUser('MANAGER'))
  await waitFor(() => expect(router.state.location.pathname).toBe('/'))
})

const publicData: PublicTracking = {
  tracking_number: 'CF7K2M9QX4TB',
  status: 'IN_TRANSIT',
  status_label: 'В пути',
  status_changed_at: '2026-12-11T06:00:00Z',
  company_name: 'Silk Road Cargo',
  origin_country: 'CN',
  origin_country_label: 'Китай',
  origin_city: 'Guangzhou',
  destination_country: 'KG',
  destination_country_label: 'Кыргызстан',
  destination_city: 'Бишкек',
  pieces: 3,
  planned_delivery_date: '2026-12-20',
  timeline: portalShipment.timeline,
}

test('public tracking page works without login', async () => {
  const get = vi.spyOn(api, 'get').mockResolvedValue({ data: publicData })
  renderRoute('/t/abc_DEF-123', null)
  expect(await screen.findByText('CF7K2M9QX4TB')).toBeInTheDocument()
  expect(screen.getByText('Silk Road Cargo')).toBeInTheDocument()
  expect(screen.getByText('20.12.2026')).toBeInTheDocument()
  expect(get).toHaveBeenCalledWith('/tracking/abc_DEF-123/')
})

test('public tracking page explains an invalid link', async () => {
  vi.spyOn(api, 'get').mockRejectedValue(new ApiError('Not found', 404, 'not_found'))
  renderRoute('/t/revoked', null)
  expect(await screen.findByText('Ссылка не работает')).toBeInTheDocument()
})

test('manager invites a customer contact into the portal from the customer card', async () => {
  vi.spyOn(api, 'get').mockImplementation(async (url: string) => {
    if (url === '/customers/7/') return { data: customer }
    if (url === '/shipments/') return page([])
    if (url === '/customers/7/portal-access/') return { data: { members: [], invitations: [] } }
    throw new Error(url)
  })
  const post = vi.spyOn(api, 'post').mockResolvedValue({
    data: {
      members: [],
      invitations: [{ id: 3, email: 'buyer@example.kg', invite_url: 'http://localhost:5173/invite/tok', expires_at: '2026-12-17T10:00:00Z' }],
    },
  })
  renderRoute('/customers/7', makeUser('MANAGER'))

  expect(await screen.findByText('Доступа к кабинету пока ни у кого нет.')).toBeInTheDocument()
  await userEvent.type(screen.getByLabelText('Email клиента'), 'buyer@example.kg')
  await userEvent.click(screen.getByRole('button', { name: 'Пригласить' }))
  expect(post).toHaveBeenCalledWith('/customers/7/portal-access/', { email: 'buyer@example.kg' })
  expect(await screen.findByDisplayValue('http://localhost:5173/invite/tok')).toBeInTheDocument()
})
