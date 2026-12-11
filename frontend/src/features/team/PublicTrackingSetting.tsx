import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'
import { api } from '@/services/api'
import { call } from '@/services/http'

interface CurrentOrganization {
  id: number
  name: string
  public_tracking_enabled: boolean
}

/** Company-wide switch for public tracking links. Only the OWNER can change it (checked on the backend too). */
export function PublicTrackingSetting({ canEdit }: { canEdit: boolean }) {
  const queryClient = useQueryClient()
  const key = ['organization', 'current']
  const organization = useQuery({
    queryKey: key,
    queryFn: () => call(api.get<CurrentOrganization>('/organizations/current/')),
  })
  const update = useMutation({
    mutationFn: (enabled: boolean) =>
      call(api.patch<CurrentOrganization>('/organizations/current/', { public_tracking_enabled: enabled })),
    onSuccess: (data) => {
      queryClient.setQueryData(key, data)
      void queryClient.invalidateQueries({ queryKey: ['shipments'] })
    },
  })

  if (organization.isPending) return <Spinner />
  if (organization.isError) return <FormAlert message={organization.error.message} />
  const enabled = organization.data.public_tracking_enabled

  return (
    <div className="space-y-2">
      <label className="flex items-start gap-3 text-sm">
        <input
          type="checkbox"
          className="mt-1"
          checked={enabled}
          disabled={!canEdit || update.isPending}
          onChange={(e) => update.mutate(e.target.checked)}
        />
        <span>
          <span className="font-medium">Публичные ссылки отслеживания</span>
          <span className="block text-muted">
            {enabled
              ? 'Включено: получатели видят статус груза по ссылке без входа (только маршрут и статусы).'
              : 'Выключено: все выданные ссылки перестали работать. Новые создать нельзя.'}
          </span>
        </span>
      </label>
      {!canEdit && <p className="text-xs text-muted">Изменить может только владелец компании.</p>}
      {update.isError && <FormAlert message={update.error.message} />}
    </div>
  )
}
