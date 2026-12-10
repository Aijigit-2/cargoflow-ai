import { Link } from 'react-router'

import { Spinner } from '@/components/ui/Spinner'

import { useDocuments } from './api'
import { DocumentStatusBadge } from './DocumentStatusBadge'
import { UploadZone } from './UploadZone'

/** Documents linked to one shipment, plus upload straight into it. */
export function ShipmentDocuments({ shipmentId }: { shipmentId: number }) {
  const documents = useDocuments({ shipment: shipmentId })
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
              <DocumentStatusBadge status={d.status} />
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted">Документов нет.</p>
      )}
      <UploadZone shipmentId={shipmentId} />
    </div>
  )
}
