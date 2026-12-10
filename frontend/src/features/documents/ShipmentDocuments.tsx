import { Link } from 'react-router'

import { FormAlert } from '@/components/ui/FormAlert'
import { Spinner } from '@/components/ui/Spinner'

import { useDocuments, useDocumentVisibility } from './api'
import { DocumentStatusBadge } from './DocumentStatusBadge'
import { UploadZone } from './UploadZone'

/** Documents linked to one shipment, plus upload straight into it. */
export function ShipmentDocuments({ shipmentId, canShare }: { shipmentId: number; canShare: boolean }) {
  const documents = useDocuments({ shipment: shipmentId })
  const visibility = useDocumentVisibility()
  return (
    <div className="space-y-3">
      {documents.isPending ? (
        <Spinner />
      ) : documents.data?.count ? (
        <ul className="divide-y divide-border text-sm">
          {documents.data.results.map((d) => (
            <li key={d.id} className="flex items-center justify-between gap-3 py-2">
              <Link to={`/documents/${d.id}`} className="truncate text-primary hover:text-primary-hover">
                {d.original_name}
              </Link>
              <div className="flex shrink-0 items-center gap-3">
                {canShare ? (
                  <label className="flex items-center gap-1.5 text-xs text-muted">
                    <input
                      type="checkbox"
                      checked={d.visible_to_client}
                      disabled={visibility.isPending}
                      onChange={(e) => visibility.mutate({ id: d.id, visible: e.target.checked })}
                    />
                    Видно клиенту
                  </label>
                ) : (
                  d.visible_to_client && <span className="text-xs text-muted">Видно клиенту</span>
                )}
                <DocumentStatusBadge status={d.status} />
              </div>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted">Документов нет.</p>
      )}
      {visibility.isError && <FormAlert message={visibility.error.message} />}
      <UploadZone shipmentId={shipmentId} />
    </div>
  )
}
