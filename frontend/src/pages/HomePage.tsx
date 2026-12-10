import { Card } from '@/components/ui/Card'
import { useAuth } from '@/features/auth/AuthContext'

export function HomePage() {
  const { user, membership } = useAuth()
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">Здравствуйте{user?.full_name ? `, ${user.full_name}` : ''}</h1>
        <p className="mt-1 text-sm text-muted">{membership?.organization_name}</p>
      </header>
      <Card title="Что дальше">
        <p className="text-sm text-muted">
          Доступны клиенты, грузы со статусами и историей, управление командой. Склад, рейсы и дашборд с показателями появятся в следующих этапах.
        </p>
      </Card>
    </div>
  )
}
