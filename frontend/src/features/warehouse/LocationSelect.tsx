import { forwardRef, type SelectHTMLAttributes } from 'react'

import { SelectField } from '@/components/ui/Field'

import { useLocations } from './api'

type Props = SelectHTMLAttributes<HTMLSelectElement> & { label?: string; error?: string; emptyLabel?: string }

export const LocationSelect = forwardRef<HTMLSelectElement, Props>(function LocationSelect(
  { label = 'Ячейка', emptyLabel = 'Без ячейки', ...rest },
  ref,
) {
  const locations = useLocations({ is_active: true })
  return (
    <SelectField ref={ref} label={label} {...rest}>
      <option value="">{locations.isPending ? 'Загрузка…' : emptyLabel}</option>
      {locations.data?.results.map((l) => (
        <option key={l.id} value={l.id}>
          {l.code}
          {l.name ? ` — ${l.name}` : ''}
        </option>
      ))}
    </SelectField>
  )
})
