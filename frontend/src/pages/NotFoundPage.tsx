import { Link } from 'react-router'

export function NotFoundPage() {
  return (
    <div className="mx-auto max-w-md py-24 text-center">
      <h1 className="text-2xl font-semibold">Страница не найдена</h1>
      <Link to="/" className="mt-4 inline-block text-sm font-medium text-primary hover:text-primary-hover">
        На главную
      </Link>
    </div>
  )
}
