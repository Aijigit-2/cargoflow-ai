import { useState } from 'react'

import { useCustomer, useCustomers } from './api'

/** Searchable customer select: type to filter, then choose. Value is the customer id as a string. */
export function CustomerPicker({
  value,
  onChange,
  error,
}: {
  value: string
  onChange: (id: string) => void
  error?: string
}) {
  const [search, setSearch] = useState('')
  const customers = useCustomers({ search, page_size: 20, is_active: true })
  const selected = useCustomer(Number(value))
  const options = customers.data?.results ?? []
  const selectedMissing = value && selected.data && !options.some((c) => String(c.id) === value)

  return (
    <div>
      <label htmlFor="customer-select" className="mb-1 block text-sm font-medium">
        Клиент
      </label>
      <div className="flex flex-col gap-2 sm:flex-row">
        <input
          type="search"
          aria-label="Найти клиента"
          placeholder="Найти клиента…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="rounded-md border border-border bg-surface px-3 py-2 text-sm sm:w-48"
        />
        <select
          id="customer-select"
          value={value}
          aria-invalid={Boolean(error)}
          onChange={(e) => onChange(e.target.value)}
          className={`flex-1 rounded-md border bg-surface px-3 py-2 text-sm ${error ? 'border-danger' : 'border-border'}`}
        >
          <option value="">— выберите —</option>
          {selectedMissing && <option value={value}>{selected.data!.name}</option>}
          {options.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
              {c.company_name ? ` (${c.company_name})` : ''} · {c.phone}
            </option>
          ))}
        </select>
      </div>
      {error && <p className="mt-1 text-xs text-danger">{error}</p>}
    </div>
  )
}
