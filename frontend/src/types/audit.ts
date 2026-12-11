export interface AuditEntry {
  id: number
  created_at: string
  actor_email: string
  action: string
  action_label: string
  target_type: string
  target_id: string
  target_label: string
  data: Record<string, unknown>
}

export const auditActions: Record<string, string> = {
  'member.changed': 'Изменён сотрудник',
  'invitation.created': 'Отправлено приглашение',
  'invitation.revoked': 'Отозвано приглашение',
  'invitation.accepted': 'Принято приглашение',
  'client_access.revoked': 'Закрыт доступ клиента',
  'shipment.deleted': 'Удалён груз',
  'trip.cancelled': 'Отменён рейс',
  'document.confirmed': 'Подтверждён документ',
  'document.rejected': 'Отклонён документ',
  'document.deleted': 'Удалён документ',
  'document.visibility': 'Изменена видимость документа клиенту',
  'tracking_link.created': 'Создана ссылка отслеживания',
  'tracking_link.revoked': 'Отозвана ссылка отслеживания',
  'organization.changed': 'Изменены настройки компании',
  'data.exported': 'Выгрузка данных',
  'billing.requested': 'Запрошен тариф',
  'billing.activated': 'Записана оплата',
  'billing.invoice_cancelled': 'Аннулирован счёт',
}
