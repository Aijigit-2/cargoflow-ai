import { Card } from '@/components/ui/Card'
import { useAuth } from '@/features/auth/AuthContext'
import { InvitationList } from '@/features/team/InvitationList'
import { InviteForm } from '@/features/team/InviteForm'
import { MemberTable } from '@/features/team/MemberTable'
import { PublicTrackingSetting } from '@/features/team/PublicTrackingSetting'

export function TeamPage() {
  const { membership } = useAuth()
  const isOwner = membership?.role === 'OWNER'

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <header>
        <h1 className="text-2xl font-semibold">Команда</h1>
        <p className="mt-1 text-sm text-muted">Сотрудники {membership?.organization_name} и их роли.</p>
      </header>
      {isOwner && (
        <Card title="Пригласить сотрудника">
          <InviteForm />
        </Card>
      )}
      <Card title="Сотрудники">
        <MemberTable canManage={isOwner} />
      </Card>
      {isOwner && (
        <Card title="Открытые приглашения">
          <InvitationList />
        </Card>
      )}
      <Card title="Отслеживание для клиентов">
        <PublicTrackingSetting canEdit={isOwner} />
      </Card>
    </div>
  )
}
