import { z } from 'zod'

export const passwordSchema = z
  .string()
  .min(10, 'Минимум 10 символов')
  .refine((v) => !/^\d+$/.test(v), 'Пароль не может состоять только из цифр')

export const loginSchema = z.object({
  email: z.email('Введите корректный email'),
  password: z.string().min(1, 'Введите пароль'),
})

export const registerSchema = z.object({
  organization_name: z.string().trim().min(2, 'Введите название компании').max(200),
  country: z.enum(['KG', 'KZ', 'UZ']),
  full_name: z.string().trim().min(2, 'Введите имя').max(150),
  email: z.email('Введите корректный email'),
  password: passwordSchema,
})

export const forgotSchema = z.object({ email: z.email('Введите корректный email') })

export const resetSchema = z
  .object({ new_password: passwordSchema, confirm: z.string() })
  .refine((v) => v.new_password === v.confirm, { path: ['confirm'], message: 'Пароли не совпадают' })

export type LoginValues = z.infer<typeof loginSchema>
export type RegisterValues = z.infer<typeof registerSchema>
export type ForgotValues = z.infer<typeof forgotSchema>
export type ResetValues = z.infer<typeof resetSchema>
