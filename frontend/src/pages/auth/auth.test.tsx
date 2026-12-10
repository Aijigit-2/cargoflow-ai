import { screen, waitFor } from '@testing-library/react'
import { userEvent } from '@testing-library/user-event'

import { authApi } from '@/features/auth/api'
import { session } from '@/features/auth/session'
import { ApiError } from '@/services/api'
import { makeUser, renderRoute } from '@/test/renderWithProviders'

afterEach(() => {
  vi.restoreAllMocks()
  session.setAccessToken(null)
  localStorage.clear()
})

test('anonymous user is redirected to login', async () => {
  const { router } = renderRoute('/')
  expect(await screen.findByRole('heading', { name: 'Вход' })).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/login')
})

test('successful login opens the dashboard and keeps the token in memory', async () => {
  const user = makeUser('MANAGER')
  const login = vi.spyOn(authApi, 'login').mockResolvedValue({ access: 'new-access', user })
  renderRoute('/login')

  await userEvent.type(await screen.findByLabelText('Email'), 'owner@example.com')
  await userEvent.type(screen.getByLabelText('Пароль'), 'secret-password')
  await userEvent.click(screen.getByRole('button', { name: 'Войти' }))

  expect(await screen.findByText('Здравствуйте, Айбек')).toBeInTheDocument()
  expect(login).toHaveBeenCalledWith('owner@example.com', 'secret-password')
  expect(session.getAccessToken()).toBe('new-access')
  expect(session.getOrganization()).toBe('silk-road')
})

test('failed login shows the server message', async () => {
  vi.spyOn(authApi, 'login').mockRejectedValue(new ApiError('Неверный email или пароль.', 401, 'invalid_credentials'))
  renderRoute('/login')

  await userEvent.type(await screen.findByLabelText('Email'), 'owner@example.com')
  await userEvent.type(screen.getByLabelText('Пароль'), 'wrong')
  await userEvent.click(screen.getByRole('button', { name: 'Войти' }))

  expect(await screen.findByRole('alert')).toHaveTextContent('Неверный email или пароль.')
})

test('registration validates fields before calling the API', async () => {
  const registerCall = vi.spyOn(authApi, 'register')
  renderRoute('/register')

  await userEvent.click(await screen.findByRole('button', { name: 'Создать аккаунт' }))

  expect(await screen.findByText('Введите название компании')).toBeInTheDocument()
  expect(screen.getByText('Минимум 10 символов')).toBeInTheDocument()
  expect(registerCall).not.toHaveBeenCalled()
})

test('registration maps a server field error onto the field', async () => {
  vi.spyOn(authApi, 'register').mockRejectedValue(
    new ApiError('Проверьте введённые данные.', 400, 'validation_error', {
      email: ['Пользователь с таким email уже существует.'],
    }),
  )
  renderRoute('/register')

  await userEvent.type(await screen.findByLabelText('Название компании'), 'Silk Road Cargo')
  await userEvent.type(screen.getByLabelText('Ваше имя'), 'Айбек')
  await userEvent.type(screen.getByLabelText('Email'), 'taken@example.com')
  await userEvent.type(screen.getByLabelText('Пароль'), 'Very-secure-pass-2026')
  await userEvent.click(screen.getByRole('button', { name: 'Создать аккаунт' }))

  expect(await screen.findByText('Пользователь с таким email уже существует.')).toBeInTheDocument()
})

test('logout clears the session', async () => {
  const logout = vi.spyOn(authApi, 'logout').mockResolvedValue(undefined)
  const { router } = renderRoute('/', makeUser())

  await userEvent.click(await screen.findByRole('button', { name: /Выйти/ }))

  await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
  expect(logout).toHaveBeenCalled()
  expect(session.getAccessToken()).toBeNull()
})
